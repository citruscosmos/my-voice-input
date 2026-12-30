"""「super+h」のような組み合わせの録音キー。GNOME の設定は、偽の gsettings で試す。"""
import json
from types import SimpleNamespace as K

import pytest

from voice_input import app, linux_keys as lk

SUPER, CTRL, H = K(name="cmd"), K(name="ctrl"), K(char="h", vk=104)


class Rec:
    def __init__(self): self.log = []
    def start(self): self.log.append("start")
    def stop(self): self.log.append("stop")


def make(key="super+h"):
    now = [0.0]; rec = Rec(); return app.Trigger(key, rec, lambda r: None, clock=lambda: now[0]), rec.log, now


def test_names():
    assert lk.split("super+h") == ({"super"}, "h") and lk.split("Win+h")[0] == lk.split("cmd+h")[0] == {"super"}
    assert lk.split("f9") == (frozenset(), "f9") and lk.split("ctrl_r") == (frozenset(), "ctrl_r") and lk.split("+") == (frozenset(), "+")
    for bad in ("a+h", "super+"):
        with pytest.raises(ValueError): lk.split(bad)


def test_au05_short_and_long_press():  # AU05 は super、h の順に押し、同じ順に離す
    t, log, now = make()
    def push(sec): t.press(SUPER); t.press(H); now[0] += sec; t.release(SUPER); assert t.down; t.release(H); now[0] += 1
    push(0.12); assert log == ["start"]
    push(0.12); assert log == ["start", "stop"]
    push(2.6); assert log == ["start", "stop", "start", "stop"] and not t.held


def test_only_the_exact_combination_starts():
    t, log, _ = make()
    t.press(H); t.release(H); t.press(CTRL); t.press(SUPER); t.press(H); assert log == []
    t.release(H); t.release(CTRL); t.press(H); assert log == ["start"]


def test_paste_waits_until_the_keys_are_released(monkeypatch):
    t, _, _ = make(); t.press(SUPER); slept = []
    monkeypatch.setattr(app.time, "sleep", lambda s: slept.append(s) or t.release(SUPER)); t.wait_release(); assert len(slept) == 1


class Gnome:
    """設定の値と既定の値を持つ、偽の GNOME。"""
    def __init__(self, monkeypatch, values):
        self.default = {k: list(v) for k, v in values.items()}; self.now = dict(self.default); self.log = []
        monkeypatch.setattr(lk, "gsettings", self.call); monkeypatch.setattr(lk.shutil, "which", lambda n: n); monkeypatch.setattr(lk.time, "sleep", lambda s: None); monkeypatch.setattr(lk.atexit, "register", lambda *a: None)
        monkeypatch.setenv("XDG_CURRENT_DESKTOP", "ubuntu:GNOME")
        monkeypatch.setattr(lk.subprocess, "run", lambda cmd, **k: K(stdout="\n".join(f"{s} {n} {v or '@as []'}" for (s, n), v in self.now.items() if s == cmd[2]) + f"\n{cmd[2]} volume-step 6"))
    def call(self, op, schema, name, *v):
        if op == "set": self.now[schema, name] = lk.ast.literal_eval(v[0])
        if op == "reset": self.now[schema, name] = self.default[schema, name]
        return str(self.now[schema, name] or "@as []")


WM, SHELL = lk.SCHEMAS[:2]


def test_gnome_shortcut_is_removed_and_restored(monkeypatch, tmp_path):
    g = Gnome(monkeypatch, {(WM, "minimize"): ["<Super>h"], (WM, "close"): ["<Alt>F4", "<Primary><Super>h"], (SHELL, "x"): ["<Mod4>H", "<Super>m"], (SHELL, "y"): []}); before = dict(g.now); f = tmp_path / "f.json"
    lk.free("super+h", f)
    assert g.now == {**before, (WM, "minimize"): [], (SHELL, "x"): ["<Super>m"]} and len(json.loads(f.read_text())) == 2
    lk.free("super+h", f); assert g.now[WM, "minimize"] == []  # 強制終了のあとの起動でも、元の値を失わない
    lk.restore(f); assert g.now == before and not f.exists()
    lk.restore(f)


def test_changes_made_meanwhile_and_custom_values_are_kept(monkeypatch, tmp_path):
    g = Gnome(monkeypatch, {(WM, "minimize"): ["<Super>h"], (SHELL, "x"): ["<Super>h"]}); g.now[SHELL, "x"] = ["<Super>j", "<Super>h"]; f = tmp_path / "f.json"
    lk.free("super+h", f); g.now[WM, "minimize"] = ["<Super>k"]; lk.restore(f)
    assert g.now == {(WM, "minimize"): ["<Super>k"], (SHELL, "x"): ["<Super>j", "<Super>h"]}


def test_single_keys_do_not_touch_gnome(monkeypatch, tmp_path):
    g = Gnome(monkeypatch, {(WM, "a"): ["F9"]}); lk.free("f9", tmp_path / "f.json"); assert g.now[WM, "a"] == ["F9"] and not list(tmp_path.iterdir())
