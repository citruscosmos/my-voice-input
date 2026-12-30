import sys
from types import SimpleNamespace as K

import pytest

from voice_input import app


class Rec:
    def __init__(self): self.log = []
    def start(self): self.log.append("start"); return "録音"
    def stop(self): self.log.append("stop")


def trigger():
    rec, got, now = Rec(), [], [0.0]
    return app.Trigger("f9", rec, got.append, clock=lambda: now[0]), rec, got, now


F9 = K(name="f9")


def test_long_press_records_while_held_and_ignores_repeat_and_other_keys():
    t, rec, got, now = trigger()
    a = K(char="a", vk=65)
    for k in (F9, F9, a, F9): t.press(k)
    t.release(a); now[0] = 2
    assert rec.log == ["start"] and got == ["録音"]
    t.release(F9); t.release(F9)
    assert rec.log == ["start", "stop"]


def test_short_press_starts_and_next_press_stops():
    t, rec, got, now = trigger()
    t.press(F9); now[0] = 0.1; t.release(F9); now[0] = 9
    assert rec.log == ["start"]
    t.press(F9); assert rec.log == ["start", "stop"]
    now[0] = 12; t.release(F9); assert rec.log == ["start", "stop"]  # 止めるときに長く押しても、何も起きない
    t.press(F9); assert rec.log == ["start", "stop", "start"] and len(got) == 2


def test_forgotten_recording_is_stopped(monkeypatch):
    import numpy as np
    monkeypatch.setattr(app, "MAX_SECONDS", 1)
    rec = app.Recording(); rec.add(np.zeros(2 * app.RATE, "float32"))
    utt = K(feed=lambda x: False, finish=lambda x: "結果")
    assert app.process(K(begin=lambda: utt), rec, rec.done.set)[0] == "結果"


def test_words_are_merged_by_name():
    assert app.merge_words("# x\nA=あ,い\n", "\nA=い,う\nB=び\nC") == ["A=あ,い,う", "B=び", "C"]


def test_key_names():
    assert [app.key_name(k) for k in (K(name="f9"), K(char="A"), K(char=None, vk=233))] == ["f9", "a", "vk:233"]


def test_config_is_created_and_user_values_win(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "HOME", tmp_path / "h")
    assert app.load_config()["key"] == "f9"
    (tmp_path / "h/config.toml").write_text('key = "f13"\n', encoding="utf-8")
    c = app.load_config()
    assert c["key"] == "f13" and c["threshold"] == 0.60


def test_config_saved_by_notepad_with_bom(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "HOME", tmp_path)
    (tmp_path / "config.toml").write_text('key = "f8"\n', encoding="utf-8-sig")
    assert app.load_config()["key"] == "f8"


def test_log_has_no_spoken_text(tmp_path, monkeypatch):
    from voice_input import tray
    monkeypatch.setattr(tray, "HOME", tmp_path)
    tray.log("[1.0 秒の声]", "ひみつの話")
    assert "ひみつ" not in (tmp_path / "log.txt").read_text(encoding="utf-8")


def test_autostart_registers_and_removes(tmp_path, monkeypatch):
    import sys
    from contextlib import nullcontext
    from voice_input import tray
    reg = {}
    monkeypatch.setitem(sys.modules, "winreg", K(HKEY_CURRENT_USER=1, REG_SZ=1, CreateKey=lambda *a: nullcontext("k"),
        SetValueEx=lambda k, n, z, t, v: reg.__setitem__(n, v), DeleteValue=lambda k, n: reg.pop(n)))
    monkeypatch.setattr(sys, "platform", "win32")
    (tmp_path / "voice-input-tray.exe").touch(); monkeypatch.setattr(sys, "argv", [str(tmp_path / "voice-input")])
    tray.set_autostart(True); assert reg == {"VoiceInput": f'"{tmp_path / "voice-input-tray.exe"}"'}
    tray.set_autostart(False); assert reg == {}


class FakeSound:
    """マイクの出入りを真似る sounddevice。同じマイクが 2 つの方式で出る。"""

    def __init__(self):
        self.opened, self.closed, self.default, self.fail = [], 0, 0, False
        self.devices = [dict(index=i, name=n, max_input_channels=c, hostapi=h) for i, (n, c, h) in enumerate(
            [("内蔵マイク", 2, 0), ("スピーカー", 0, 0), ("AU05 マイク", 1, 0), ("AU05 マイク", 1, 1)])]

    def query_devices(self, kind=None): return self.devices[self.default] if kind else self.devices
    def _terminate(self): pass
    def _initialize(self): pass

    def InputStream(self, device, callback, **_):
        import numpy as np
        from contextlib import contextmanager

        @contextmanager
        def stream():
            if self.fail: raise OSError("使用中")
            self.opened.append(device); callback(np.ones((1600, 1), "float32")); yield; self.closed += 1
        return stream()


def record(rec):
    import time
    r = rec.start(); assert r.ready.wait(2); rec.stop(); time.sleep(0.05); return r


def test_microphone_is_reopened_and_default_change_is_followed(monkeypatch):
    import sys
    sd = FakeSound(); monkeypatch.setitem(sys.modules, "sounddevice", sd)
    ready = []; rec = app.Recorder("", lambda: ready.append(1))
    a = record(rec); sd.default = 2; b = record(rec)
    assert sd.opened == [0, 2] and sd.closed == 2 and len(ready) == 2
    assert len(a.audio()) == 1600 and (a.device, b.device) == ("内蔵マイク", "AU05 マイク")


def test_microphones_are_tried_one_after_another_and_closed_before_exit(monkeypatch, capsys):
    import sys, time
    from contextlib import contextmanager
    sd = FakeSound(); monkeypatch.setitem(sys.modules, "sounddevice", sd); get = sd.InputStream; log = []

    @contextmanager
    def slow(device, callback, **k):  # 閉じるのに時間がかかるマイク
        with get(device, callback): log.append("開く"); yield; time.sleep(0.2); log.append("閉じる")
    sd.InputStream = slow; monkeypatch.setattr(app.time, "sleep", lambda s, f=time.sleep: f(min(s, 0.2)))
    app.show_microphones()
    assert log == ["開く", "閉じる"] * 2 and capsys.readouterr().out.count("声が届いている") == 2


def test_named_microphone_and_errors(monkeypatch):
    import sys
    sd = FakeSound(); monkeypatch.setitem(sys.modules, "sounddevice", sd)
    record(app.Recorder("au05")); assert sd.opened == [2]
    assert "見つかりません" in record(app.Recorder("ない")).error
    sd.fail = True; assert "使用中" in record(app.Recorder("")).error


def test_telemetry_is_off_before_onnxruntime_is_loaded():
    import subprocess
    import sys
    code = "import sys, os, voice_input.app; assert 'onnxruntime' not in sys.modules; print(os.environ['ORT_DISABLE_TELEMETRY'])"
    assert subprocess.run([sys.executable, "-c", code], capture_output=True, text=True).stdout.strip() == "1"


def test_silent_or_short_recordings_are_not_enrolled():
    import numpy as np
    voice = np.random.default_rng(0).normal(0, 0.1, 2 * app.RATE).astype("float32")
    assert app.clip_problem(voice) == ""
    assert "短すぎ" in app.clip_problem(voice[: app.RATE])
    assert "届いていません" in app.clip_problem(voice * 0)


def test_recording_stops_when_the_microphone_cannot_be_opened():
    rec = app.Recording(); rec.error = "使用中"
    utt = K(feed=lambda x: False, finish=lambda x: "結果")
    assert app.process(K(begin=lambda: utt), rec, rec.done.set)[0] == "結果"


def test_recording_stops_early_when_no_sound_arrives(monkeypatch):
    import numpy as np
    monkeypatch.setattr(app, "SILENT_SECONDS", 0.2); monkeypatch.setattr(app, "MAX_SECONDS", 0.8)
    utt = K(feed=lambda x: False, finish=lambda x: "結果")
    def seconds(rec): t = app.time.monotonic(); app.process(K(begin=lambda: utt), rec, rec.done.set); return app.time.monotonic() - t
    assert seconds(app.Recording()) < 0.7
    rec = app.Recording(); rec.add(np.zeros(100, "float32")); assert seconds(rec) > 0.7  # 音が届いていれば続ける


@pytest.mark.skipif(sys.platform != "win32", reason="Windows の登録を使う")
def test_notifications_carry_the_app_name():
    import ctypes, winreg
    from voice_input import tray
    tray.show_app_name()
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\AppUserModelId\citruscosmos.my-voice-input") as k:
        assert winreg.QueryValueEx(k, "DisplayName")[0] == "my-voice-input"
    got = ctypes.c_wchar_p()
    assert ctypes.windll.shell32.GetCurrentProcessExplicitAppUserModelID(ctypes.byref(got)) == 0
    assert got.value == "citruscosmos.my-voice-input"


def test_enroll_starts_recording_before_showing_each_sentence(monkeypatch, tmp_path, capsys):
    import numpy as np
    sd = FakeSound(); monkeypatch.setitem(sys.modules, "sounddevice", sd); monkeypatch.setattr(app, "HOME", tmp_path)
    voice = np.random.default_rng(0).normal(0, 0.1, 2 * app.RATE).astype("float32"); quiet = np.zeros(app.RATE, "float32")
    monkeypatch.setattr(app.Recording, "audio", lambda self: np.concatenate([quiet, voice, quiet]))
    got = []; asked = []
    engine = K(enroll=lambda clips, progress: got.extend(clips) or progress(0, 0) or progress(1, 0) or [0.9] * 6, save=lambda p: None)
    monkeypatch.setattr(app, "make_engine", lambda cfg: engine)
    monkeypatch.setattr("builtins.input", lambda text: asked.append((text, len(sd.opened), sd.closed)))
    app.enroll({"microphone": "", "threshold": 0.6})
    assert len(asked) == 6 and all(o == c + 1 for _, o, c in asked)  # 文が出たときには、もう録音している
    assert all(t in a for t, (a, *_) in zip(app.ENROLL_TEXTS, asked))
    assert all(2 * app.RATE <= len(c) < 2.5 * app.RATE for c in got)  # 前後の無音は使わない
    assert "解析が終わりました" in capsys.readouterr().out


def test_this_version_is_explained_in_the_changelog():
    from pathlib import Path

    from voice_input import version
    root = Path(__file__).parents[1]; now = app.tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    top = (root / "CHANGELOG.md").read_text(encoding="utf-8").split("\n## ")[1]
    assert version() == now and top.startswith(f"{now}（") and "**更新したほうがよい人:**" in top


def test_first_paste_key_depends_on_the_system(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "HOME", tmp_path); want = {"linux": "ctrl+shift+v", "darwin": "cmd+v"}.get(sys.platform, "ctrl+v")
    assert app.load_config()["paste"] == want and f'paste = "{want}"' in (tmp_path / "config.toml").read_text(encoding="utf-8")
    (tmp_path / "config.toml").write_text('paste = "ctrl+v"', encoding="utf-8"); assert app.load_config()["paste"] == "ctrl+v"  # 自分で決めた値は変えない
