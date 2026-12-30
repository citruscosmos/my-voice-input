"""Ulanzi デバイスモード（Linux の GNOME）。設定の key に加えて、Super+H でも録音できるようにする。

Ulanzi Vibe Key AU05 の音声キーは、Linux では Super+H を送る。GNOME では「ウィンドウを最小化」のキーなので、動いている間だけ外し、
終わるときに戻す。強制終了しても戻せるように、外したものはファイルに書いておき、次に起動したときに戻す。
"""
from __future__ import annotations

import ast
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

KEY = "<Super>h"
SUPER = {"cmd", "cmd_l", "cmd_r"}  # pynput での Super の名前
MODIFIERS = SUPER | {m + side for m in ("ctrl", "alt", "shift") for side in ("", "_l", "_r")} | {"alt_gr"}
SCHEMAS = ("org.gnome.desktop.wm.keybindings", "org.gnome.shell.keybindings", "org.gnome.mutter.keybindings",
           "org.gnome.mutter.wayland.keybindings", "org.gnome.settings-daemon.plugins.media-keys")


def available() -> bool:
    return "GNOME" in os.environ.get("XDG_CURRENT_DESKTOP", "").upper() and bool(shutil.which("gsettings"))


def gsettings(*args: str) -> str:
    return subprocess.run(["gsettings", *args], check=True, capture_output=True, text=True).stdout.strip()


def values(text: str) -> list:
    return ast.literal_eval(text.removeprefix("@as "))


def same(accel) -> bool:
    return isinstance(accel, str) and accel.lower().replace("<mod4>", "<super>") == KEY.lower()


def free(path: Path) -> None:
    """GNOME が Super+H を使っていたら外す。元の値は path に残す。"""
    saved = []
    for schema in SCHEMAS:
        listed = subprocess.run(["gsettings", "list-recursively", schema], capture_output=True, text=True).stdout
        for line in listed.splitlines():
            _, name, value = (line.split(" ", 2) + ["", ""])[:3]
            if not value.startswith("["):  # 音量の刻みなど、キーでない設定
                continue
            old = values(value)
            left = [a for a in old if not same(a)]
            if left != old:
                saved.append([schema, name, old, left])
                new = path.with_suffix(".new")  # 外す前に書く。書きかけが残らないように、別の名前で書いてから置き換える
                new.write_text(json.dumps(saved), encoding="utf-8")
                os.replace(new, path)
                gsettings("set", schema, name, str(left))
    if saved:
        time.sleep(0.5)  # GNOME が手放してから、録音のキーとして登録する


class KeepH:
    """X11 で、Super を押し始めてから h を離すまで、h を使っているアプリに渡さない。

    AU05 は Super を h より先に離す。その間に h の連打が届くと、ただの「h」として入力される（長押し 40 回のうち 9 回）。
    """

    def __init__(self):
        from Xlib import XK, display

        self.display = display.Display()
        self.code = self.display.keysym_to_keycode(XK.string_to_keysym("h"))
        self.on = False

    def __call__(self, on: bool) -> None:
        from Xlib import X, error

        if on == self.on:
            return
        self.on, root = on, self.display.screen().root
        for lock in (0, X.LockMask, X.Mod2Mask, X.LockMask | X.Mod2Mask):  # CapsLock と NumLock がついているときも
            if on:
                root.grab_key(self.code, lock, False, X.GrabModeAsync, X.GrabModeAsync, onerror=error.CatchError())
            else:
                root.ungrab_key(self.code, lock, onerror=error.CatchError())
        self.display.sync()
        while self.display.pending_events():  # 受け取った h は捨てる
            self.display.next_event()


def restore(path: Path) -> None:
    """外した割り当てを戻す。外している間に利用者が変えたものは、そのままにする。"""
    if not path.exists():
        return
    for schema, name, old, left in json.loads(path.read_text(encoding="utf-8")):
        if values(gsettings("get", schema, name)) != left:
            continue
        gsettings("reset", schema, name)  # 元が既定の値だったときに、既定のままに戻すため
        if values(gsettings("get", schema, name)) != old:
            gsettings("set", schema, name, str(old))
    path.unlink()
