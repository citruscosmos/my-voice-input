"""Linux で「super+h」のような組み合わせを録音のキーに使う。

GNOME が同じ組み合わせを使っていると（super+h は「ウィンドウを最小化」）、動いている間だけ外し、終わるときに戻す。
途中で強制終了しても戻せるように、外したものはファイルに書いておき、次に起動したときに戻す。
"""
from __future__ import annotations

import ast
import atexit
import json
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

MODS = {"ctrl": "<Control>", "alt": "<Alt>", "shift": "<Shift>", "super": "<Super>"}
ALIAS = {"cmd": "super", "win": "super", "control": "ctrl", "primary": "ctrl", "mod1": "alt", "mod4": "super"}
SCHEMAS = ("org.gnome.desktop.wm.keybindings", "org.gnome.shell.keybindings", "org.gnome.mutter.keybindings",
           "org.gnome.mutter.wayland.keybindings", "org.gnome.settings-daemon.plugins.media-keys")


def modifier(name: str) -> str | None:
    """「cmd」「ctrl_l」のような名前が修飾キーなら、左右を区別しない名前にする。"""
    name = re.sub(r"_(l|r|gr)$", "", name.lower())
    name = ALIAS.get(name, name)
    return name if name in MODS else None


def split(key: str) -> tuple[frozenset[str], str]:
    """「super+h」を、修飾キーと本体のキーに分ける。「ctrl_r」のような 1 つのキーは、そのまま本体にする。"""
    *mods, last = key.rsplit("+") if len(key) > 1 else [key]
    names = [modifier(m) for m in mods]
    if None in names or not last:
        raise ValueError(f"キーの組み合わせが分かりません: {key}（例: super+h）")
    return frozenset(names), last


def gsettings(*args: str) -> str:
    return subprocess.run(["gsettings", *args], check=True, capture_output=True, text=True).stdout.strip()


def same(accel: str, mods: frozenset[str], key: str) -> bool:
    """GNOME の書き方（<Super>h）が、同じ組み合わせを指すか。"""
    names = {modifier(m) for m in re.findall(r"<(\w+)>", accel)}
    return names == mods and re.sub(r"<\w+>", "", accel).lower() == key.lower()


def write(path: Path, saved: list) -> None:
    new = path.with_suffix(".new")
    new.write_text(json.dumps(saved), encoding="utf-8")
    os.replace(new, path)


def free(key: str, path: Path) -> None:
    """GNOME が同じ組み合わせを使っていたら外す。元の値は path に残す。"""
    restore(path)
    mods, last = split(key)
    if not mods or not shutil.which("gsettings") or "GNOME" not in os.environ.get("XDG_CURRENT_DESKTOP", "").upper():
        return
    atexit.register(restore, path)
    saved = []
    for schema in SCHEMAS:
        listed = subprocess.run(["gsettings", "list-recursively", schema], capture_output=True, text=True).stdout
        for line in listed.splitlines():
            _, _, rest = line.partition(" ")
            name, _, value = rest.partition(" ")
            if not value.startswith("["):  # 音量の刻みなど、キーでない設定
                continue
            old = ast.literal_eval(value)
            if any(isinstance(a, str) and same(a, mods, last) for a in old):
                left = [a for a in old if not same(a, mods, last)]
                saved.append([schema, name, old, left])
                write(path, saved)  # 外す前に書く
                gsettings("set", schema, name, str(left))
    if saved:
        time.sleep(0.5)  # GNOME が手放してから、録音のキーとして登録する


def restore(path: Path) -> None:
    """外した割り当てを戻す。外している間に利用者が変えたものは、そのままにする。"""
    if not path.exists():
        return
    for schema, name, old, left in json.loads(path.read_text(encoding="utf-8")):
        if ast.literal_eval(gsettings("get", schema, name).removeprefix("@as ")) != left:
            continue
        gsettings("reset", schema, name)  # 元が既定の値だったときに、既定のままに戻すため
        if ast.literal_eval(gsettings("get", schema, name).removeprefix("@as ")) != old:
            gsettings("set", schema, name, str(old))
    path.unlink()


def grab(key: str) -> None:
    """X11 で、組み合わせが使っているアプリに届かないようにする（届くと「h」が入る）。押されたことは、別に見張って知る。"""
    from Xlib import X, XK, display, error

    from .wayland import KEY_NAMES

    mods, last = split(key)
    d = display.Display()
    code = d.keysym_to_keycode(XK.string_to_keysym(last if len(last) == 1 else KEY_NAMES.get(last, last.capitalize())))
    if not code:
        raise SystemExit(f"録音のキー {key} が分かりません。「voice-input keys」で調べてください。")
    mask = sum({"ctrl": X.ControlMask, "alt": X.Mod1Mask, "shift": X.ShiftMask, "super": X.Mod4Mask}[m] for m in mods)
    until = time.monotonic() + 3
    while True:  # GNOME が割り当てを外すまで、少し待つ
        taken = error.CatchError(error.BadAccess)
        for lock in (0, X.LockMask, X.Mod2Mask, X.LockMask | X.Mod2Mask):  # CapsLock と NumLock がついていても受け取る
            d.screen().root.grab_key(code, mask | lock, True, X.GrabModeAsync, X.GrabModeAsync, onerror=taken)
        d.sync()
        if not taken.get_error():
            break
        if time.monotonic() > until:
            raise SystemExit(f"録音のキー {key} は、ほかのアプリか画面の設定が使っています。設定の key を別のキーにしてください。")
        time.sleep(0.2)

    def drain() -> None:
        while True:
            d.next_event()

    threading.Thread(target=drain, daemon=True).start()
