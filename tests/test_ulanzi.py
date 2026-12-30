"""Ulanzi デバイスモード（key に加えて Super+H でも録音する）。GNOME の設定は、偽の gsettings で試す。"""
import json
from types import SimpleNamespace as K

import pytest

from voice_input import app, ulanzi as ul, wayland

SUPER, CTRL, H, F9 = K(name="cmd"), K(name="ctrl"), K(char="h", vk=104), K(name="f9")


class Rec:
    def __init__(self): self.log = []
    def start(self): self.log.append("start")
    def stop(self): self.log.append("stop")


def make(key="f9", on=True):
    now = [0.0]; rec = Rec(); return app.Trigger(key, rec, lambda r: None, clock=lambda: now[0], super_h=on), rec.log, now


def au05(t, now, sec):  # AU05 は Super、h の順に押し、同じ順に離す
    t.press(SUPER); t.press(H); now[0] += sec; t.release(SUPER); assert t.down; t.release(H); now[0] += 1; assert not t.held and not t.down


def f9(t, now, sec): t.press(F9); now[0] += sec; t.release(F9); now[0] += 1


def test_au05_short_and_long_press():
    t, log, now = make()
    au05(t, now, 0.12); assert log == ["start"]
    au05(t, now, 0.12); assert log == ["start", "stop"]
    au05(t, now, 2.6); assert log == ["start", "stop"] * 2


def test_the_key_in_the_settings_still_works_and_both_can_be_mixed():
    t, log, now = make()
    f9(t, now, 0.1); f9(t, now, 0.1); f9(t, now, 2); assert log == ["start", "stop"] * 2
    f9(t, now, 0.1); au05(t, now, 0.12); assert log == ["start", "stop"] * 3
    t, log, now = make("ctrl"); t.press(CTRL); now[0] = 1; t.release(CTRL); assert log == ["start", "stop"]  # 修飾キーを key にした人


def test_super_h_does_nothing_when_the_mode_is_off():
    t, log, now = make(on=False); t.press(SUPER); t.press(H); t.release(SUPER); t.release(H); assert log == []
    assert app.tomllib.loads(app.DEFAULT_CONFIG)["ulanzi"] is False


def test_only_super_h_starts():
    t, log, _ = make(); t.press(H); t.release(H); t.press(CTRL); t.press(SUPER); t.press(H); assert log == []


def test_h_is_kept_from_super_down_to_h_up():
    t, _, _ = make(); seen = []
    for act, k in ((t.press, SUPER), (t.press, H), (t.release, SUPER), (t.release, H), (t.press, H), (t.release, H)): act(k); seen.append(t.using_super())
    assert seen == [True, True, True, False, False, False]


def test_paste_waits_until_super_is_released(monkeypatch):
    t, _, _ = make(); t.press(SUPER); slept = []
    monkeypatch.setattr(app.time, "sleep", lambda s: slept.append(s) or t.release(SUPER)); t.wait_super(); assert len(slept) == 1


WM, SHELL = ul.SCHEMAS[:2]


class Gnome:
    """設定の値と既定の値を持つ、偽の GNOME。"""
    def __init__(self, monkeypatch, values):
        self.default = {(wayland.MEDIA_KEYS, "custom-keybindings"): []} | values; self.now = dict(self.default)
        for m in (ul, wayland): monkeypatch.setattr(m, "gsettings", self.call); monkeypatch.setattr(m.time, "sleep", lambda s: None)
        monkeypatch.setattr(ul.shutil, "which", lambda n: n); monkeypatch.setenv("XDG_CURRENT_DESKTOP", "ubuntu:GNOME")
        monkeypatch.setattr(ul.subprocess, "run", lambda cmd, **k: K(stdout="\n".join(f"{s} {n} {v or '@as []'}" for (s, n), v in self.now.items() if s == cmd[2]) + f"\n{cmd[2]} volume-step 6\n"))
    def call(self, op, schema, name="", *v):
        if op == "set": self.now[schema, name] = ul.values(v[0]) if v[0][:1] == "[" else v[0]
        if op == "reset": self.now[schema, name] = self.default[schema, name]
        return str(self.now.get((schema, name)) or "@as []")


def test_gnome_shortcut_is_removed_and_restored(monkeypatch, tmp_path):
    g = Gnome(monkeypatch, {(WM, "minimize"): ["<Super>h"], (WM, "close"): ["<Alt>F4", "<Primary><Super>h"], (SHELL, "x"): ["<Mod4>H", "<Super>m"], (SHELL, "y"): []}); before = dict(g.now); f = tmp_path / "f.json"
    ul.free(f)
    assert g.now == {**before, (WM, "minimize"): [], (SHELL, "x"): ["<Super>m"]} and len(json.loads(f.read_text())) == 2
    ul.restore(f); assert g.now == before and not f.exists()
    ul.restore(f)


def test_changes_made_meanwhile_and_custom_values_are_kept(monkeypatch, tmp_path):
    g = Gnome(monkeypatch, {(WM, "minimize"): ["<Super>h"], (SHELL, "x"): ["<Super>h"]}); g.now[SHELL, "x"] = ["<Super>j", "<Super>h"]; f = tmp_path / "f.json"
    ul.free(f); g.now[WM, "minimize"] = ["<Super>k"]; ul.restore(f)
    assert g.now[WM, "minimize"] == ["<Super>k"] and g.now[SHELL, "x"] == ["<Super>j", "<Super>h"]


def test_registered_shortcuts_are_removed_and_others_stay(monkeypatch, tmp_path):
    g = Gnome(monkeypatch, {}); monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path)); k = (wayland.MEDIA_KEYS, "custom-keybindings"); g.now[k] = ["/mine/"]
    wayland.register({wayland.SHORTCUT: "F9", wayland.ULANZI: ul.KEY}, "true"); assert g.now[k] == ["/mine/", wayland.SHORTCUT, wayland.ULANZI]
    wayland.forget(); assert g.now[k] == ["/mine/"]
