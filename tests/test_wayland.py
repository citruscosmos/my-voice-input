"""Wayland で、キーの連打の知らせから、短い押しと長い押しを見分ける。GNOME は使わない。"""
import pytest

from voice_input import app, wayland


class Rec:
    def __init__(self): self.log = []
    def start(self): self.log.append("start")
    def stop(self): self.log.append("stop")


def play(*times, end=10.0):
    """times の時刻に知らせが届いたときの、録音の開始・終了と、その時刻。"""
    now = [0.0]; rec = Rec(); got = []
    taps = wayland.Taps(app.Trigger("f9", rec, lambda r: None, clock=lambda: now[0]), 0.5, 0.03)
    events = list(times)
    while now[0] < end:
        if events and now[0] >= events[0]: taps.tap(now[0]); events.pop(0)
        else: taps.tick(now[0])
        got += [(e, round(now[0], 1)) for e in rec.log[len(got):]]; now[0] += 0.01
    return got


hold = lambda start, seconds: [start] + [start + 0.5 + i * 0.03 for i in range(int((seconds - 0.5) / 0.03))]


def test_short_press_starts_and_the_next_one_stops():
    assert play(1, 4) == [("start", 1.0), ("stop", 4.0)]
    assert play(1, 1.3) == [("start", 1.0), ("stop", 1.3)]  # 連打が始まる前の 2 回目も、別の 1 押し


def test_long_press_records_while_held():
    (a, t0), (b, t1) = play(*hold(1, 3))
    assert (a, b, t0) == ("start", "stop", 1.0) and 3.9 <= t1 <= 4.4


def test_repeats_that_arrive_late_do_not_cut_the_recording():
    times = hold(1, 3); late = [t for t in times if not 2.0 < t < 2.2]
    assert [e for e, _ in play(*late)] == ["start", "stop"] and play(*late)[1][1] >= 3.9


def test_holding_to_stop_does_not_start_again():
    assert [e for e, _ in play(1, *hold(3, 2))] == ["start", "stop"]


def test_key_names():
    assert [wayland.gnome_key(k) for k in ("f9", "f13", "pause")] == ["F9", "F13", "Pause"]
    assert [wayland.gnome_key(k) for k in ("super+h", "win+f9", "ctrl+alt+d")] == ["<Super>h", "<Super>F9", "<Alt><Control>d"]
    with pytest.raises(SystemExit, match="ctrl_r"): wayland.gnome_key("ctrl_r")


def test_other_shortcuts_are_kept(monkeypatch):
    for value, want in (("@as []", []), ("['/a/', '/b/']", ["/a/", "/b/"])):
        monkeypatch.setattr(wayland, "gsettings", lambda *a: value); assert wayland.shortcuts() == want


def test_missing_tools_and_desktops_are_explained(monkeypatch):
    monkeypatch.setattr(wayland.shutil, "which", lambda n: None if n == "wl-copy" else n)
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "KDE")
    with pytest.raises(SystemExit, match="GNOME"): wayland.check()
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "ubuntu:GNOME")
    with pytest.raises(SystemExit, match="wl-clipboard"): wayland.check()
