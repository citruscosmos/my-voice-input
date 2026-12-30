"""Linux のアイコンが、通知領域からの問い合わせに正しく答えるか。D-Bus にはつながない。"""
import sys

import pytest

if sys.platform != "linux":
    pytest.skip("Linux の仕組みを使う", allow_module_level=True)

from jeepney import DBusAddress, MessageType, Parser, new_method_call

from voice_input import tray
from voice_input.linux_tray import ITEM, ITEM_IF, MENU, MENU_IF, Icon


def ask(icon, path, interface, method, *args):
    """問い合わせと返事を、実際に送る形（バイト列）に直してから読み戻す。"""
    call = Parser().feed(new_method_call(DBusAddress(path, ":1.1", interface), method, *args).serialise(1))[0]
    return Parser().feed(icon.answer(call).serialise(2))[0]


def make(got): return Icon(tray.picture("#e02020"), "音声入力: 待機中", [("設定", lambda: got.append("設定")), ("終了", lambda: got.append("終了"))])


def test_icon_and_title_are_given():
    icon = make([]); props = ask(icon, ITEM, "org.freedesktop.DBus.Properties", "GetAll", "s", (ITEM_IF,)).body[0]
    (w, h, data), = props["IconPixmap"][1]
    assert (w, h, len(data)) == (64, 64, 64 * 64 * 4) and data[(20 * 64 + 32) * 4 :][:4] == bytes([255, 0xE0, 0x20, 0x20])  # ARGB
    assert props["Title"][1] == "音声入力: 待機中" and props["Menu"][1] == MENU
    assert ask(icon, ITEM, "org.freedesktop.DBus.Properties", "Get", "ss", (ITEM_IF, "Id")).body[0] == ("s", "my-voice-input")


def test_menu_is_listed_and_the_chosen_item_runs():
    got = []; icon = make(got)
    _, (_, _, rows) = ask(icon, MENU, MENU_IF, "GetLayout", "iias", (0, -1, [])).body
    assert [r[1][1]["label"][1] for r in rows] == ["設定", "終了"]
    ask(icon, MENU, MENU_IF, "Event", "isvu", (2, "hovered", ("i", 0), 0)); assert got == []
    ask(icon, MENU, MENU_IF, "Event", "isvu", (2, "clicked", ("i", 0), 0)); assert got == ["終了"]
    ask(icon, MENU, MENU_IF, "EventGroup", "a(isvu)", ([(1, "clicked", ("i", 0), 0)],)); assert got == ["終了", "設定"]
    ask(icon, MENU, MENU_IF, "GetGroupProperties", "aias", ([1, 2], [])); ask(icon, MENU, MENU_IF, "AboutToShow", "i", (0,))


def test_unknown_requests_get_an_error():
    assert ask(make([]), ITEM, "x.y", "Z").header.message_type == MessageType.error


def test_autostart_file(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path)); exe = tmp_path / "voice-input-tray"; exe.touch()
    monkeypatch.setattr(sys, "argv", [str(tmp_path / "voice-input")])
    tray.set_autostart(True); f = tmp_path / "autostart/my-voice-input.desktop"
    assert f'Exec="{exe}" --stay' in f.read_text(encoding="utf-8")
    tray.set_autostart(False); tray.set_autostart(False); assert not f.exists()
