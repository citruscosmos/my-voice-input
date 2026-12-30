"""macOS 用の部分。"""
import plistlib
import subprocess
import sys
import time

import pytest

from voice_input import app, mac, tray

ON_MAC = pytest.mark.skipif(sys.platform != "darwin", reason="macOS の仕組みを使う")


def test_default_paste_key_is_cmd_v():
    if sys.platform == "darwin": assert app.tomllib.loads(app.DEFAULT_CONFIG)["paste"] == "cmd+v"


def test_unknown_recording_key_is_explained():
    for ok in ("f9", "alt_r", "vk:10"): mac.check_key(ok)
    with pytest.raises(SystemExit, match="pause.*使えません"): mac.check_key("pause")


def test_autostart_opens_the_app_and_can_be_removed(tmp_path, monkeypatch):
    monkeypatch.setattr(mac, "AGENT", tmp_path / "a" / "x.plist"); monkeypatch.setattr(mac, "APP", tmp_path / "b.app")
    mac.autostart(True); p = plistlib.loads(mac.AGENT.read_bytes())
    assert p["RunAtLoad"] and p["ProgramArguments"] == ["/usr/bin/open", "-g", str(tmp_path / "b.app")]
    mac.autostart(False); mac.autostart(False); assert not mac.AGENT.exists()


@ON_MAC
def test_app_is_signed_and_rebuilt_only_when_needed(tmp_path, monkeypatch):
    monkeypatch.setattr(mac, "APP", tmp_path / "空白 と'引用.app"); monkeypatch.setattr(mac, "BUNDLE_ID", "com.citruscosmos.my-voice-input.test")
    exe = tmp_path / "it's a \"program\""; exe.touch()
    assert mac.make_app(exe, tray.picture("#4a90d9")) and not mac.make_app(exe, tray.picture("#4a90d9"))
    subprocess.run(["codesign", "--verify", "--deep", "--strict", mac.APP], check=True)
    info = plistlib.loads((mac.APP / "Contents/Info.plist").read_bytes())
    assert info["CFBundleIdentifier"] == mac.BUNDLE_ID and info["LSUIElement"] and "声" in info["NSMicrophoneUsageDescription"]
    assert mac.make_app(tmp_path / "ほか", tray.picture("#4a90d9"))


@ON_MAC
def test_clipboard_keeps_japanese(monkeypatch):
    import pyperclip
    monkeypatch.delenv("LANG", raising=False); monkeypatch.delenv("LC_ALL", raising=False); monkeypatch.setattr(mac, "press_keys", lambda k: got.append(pyperclip.paste()))
    got = []; monkeypatch.setenv("LC_ALL", "en_US.UTF-8"); pyperclip.copy("元の文字"); monkeypatch.delenv("LC_ALL")
    app.paste("日本語", "cmd+v"); assert got == ["日本語"] and pyperclip.paste() == "元の文字"


@ON_MAC
def test_only_the_recording_key_is_taken():
    if not mac.allowed(): pytest.skip("アクセシビリティの許可がない")
    import Quartz as Q
    log = []; mac.start_listening(lambda k: log.append((k.name, 1)), lambda k: log.append((k.name, 0)), "f18"); time.sleep(1)
    def send(code, down, flags=0, kind=None):
        e = Q.CGEventCreateKeyboardEvent(None, code, down); Q.CGEventSetFlags(e, flags)
        if kind: Q.CGEventSetType(e, kind)
        Q.CGEventPost(Q.kCGHIDEventTap, e); time.sleep(0.05)
    send(79, True); send(79, False); send(61, True, 0x80040, Q.kCGEventFlagsChanged); send(61, False, 0, Q.kCGEventFlagsChanged)
    mac.press_keys("cmd+v"); time.sleep(0.5)
    assert log == [("f18", 1), ("f18", 0), ("alt_r", 1), ("alt_r", 0)]  # 自分が送った cmd+v は受け取らない
