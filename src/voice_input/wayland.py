"""Wayland の GNOME（Ubuntu の標準の画面）で、録音のキーを受け取り、貼り付けのキーを送る。

Wayland では、アプリがほかのアプリのキーを読んだり送ったりできない。代わりに GNOME の仕組みを使う。
- キーを受け取る: アプリが動いている間だけ、GNOME の「カスタムショートカット」に登録する。
- キーを送る: GNOME の遠隔操作の仕組み（org.gnome.Mutter.RemoteDesktop）。アプリ向けに約束された仕組みではないので、
  GNOME の新しい版で変わることがある（42、46、50 で確認）。
"""
from __future__ import annotations

import os
import select
import shutil
import signal
import sys
import threading
import time
from pathlib import Path

from . import ulanzi
from .ulanzi import gsettings, values

MEDIA_KEYS = "org.gnome.settings-daemon.plugins.media-keys"
SHORTCUT = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/my-voice-input/"
ULANZI = SHORTCUT[:-1] + "-ulanzi/"  # Ulanzi デバイスモードの Super+H
KEYBOARD = "org.gnome.desktop.peripherals.keyboard"
REMOTE = "org.gnome.Mutter.RemoteDesktop"
KEYSYMS = {"ctrl": 0xFFE3, "shift": 0xFFE1, "alt": 0xFFE9, "insert": 0xFF63, "enter": 0xFF0D}
KEY_NAMES = {"pause": "Pause", "scroll_lock": "Scroll_Lock", "insert": "Insert", "menu": "Menu", "print_screen": "Print"}
LATE = 0.25  # キーの連打の知らせが遅れても、離したと取り違えないための余裕（秒）


def active() -> bool:
    return sys.platform == "linux" and bool(os.environ.get("WAYLAND_DISPLAY"))


def check() -> None:
    """使えない環境なら、理由と直し方を示して終わる。"""
    if "GNOME" not in os.environ.get("XDG_CURRENT_DESKTOP", "").upper() or not shutil.which("gsettings"):
        sys.exit("Wayland では、GNOME（Ubuntu の標準の画面）だけに対応しています。")
    if not (shutil.which("wl-copy") and shutil.which("wl-paste")):
        sys.exit("貼り付けに使う道具がありません。「sudo apt install wl-clipboard」を実行してください。")


def gnome_key(name: str) -> str:
    """設定ファイルのキーの名前を、GNOME の名前にする。"""
    if name[:1] == "f" and name[1:].isdigit():
        return name.upper()
    if name in KEY_NAMES:
        return KEY_NAMES[name]
    sys.exit(f"Wayland では、録音のキーに {name} を使えません。設定の key を f1〜f24、{'、'.join(KEY_NAMES)} のどれかにしてください。")


def shortcuts() -> list[str]:
    return values(gsettings("get", MEDIA_KEYS, "custom-keybindings"))


class Taps:
    """「押された」という知らせだけから、キーの上げ下げを Trigger に伝える。

    押し続けると、少し待ってから（delay）細かい間隔で（interval）知らせが続く。途切れたら離したとみなす。
    """

    def __init__(self, trigger, delay: float, interval: float):
        self.trigger, self.delay, self.interval = trigger, delay, interval
        self.first = self.last = None  # 今の 1 押しの、最初と最後の知らせの時刻

    def tap(self, now: float) -> None:
        self.tick(now)
        if self.first is not None and self.last == self.first and now - self.first < self.delay * 0.9:
            self._end()  # 連打が始まるより早いので、もう一度押した
        if self.first is None:
            self.first = now
            self.trigger.pressed()
        self.last = now

    def tick(self, now: float) -> None:
        if self.first is not None and now - self.last > (self.delay if self.last == self.first else self.interval) + LATE:
            self._end()

    def _end(self) -> None:
        held = self.last != self.first
        self.first = self.last = None
        self.trigger.released(held)


def pipe_path() -> Path:
    return Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}") / "my-voice-input.key"


def forget() -> None:
    """録音のキーの登録を消す。登録していなければ何もしない。"""
    if not ulanzi.available():
        return
    pipe_path().unlink(missing_ok=True)
    now = shortcuts()
    mine = [p for p in now if p in (SHORTCUT, ULANZI)]
    if not mine:
        return
    gsettings("set", MEDIA_KEYS, "custom-keybindings", str([p for p in now if p not in mine]))
    for p in mine:
        gsettings("reset-recursively", f"{MEDIA_KEYS}.custom-keybinding:{p}")
    if ULANZI in mine:
        time.sleep(1)  # 消える前に Super+H の元の割り当てを戻すと、重なったとみなされて効かなくなる


def register(keys: dict[str, str], command: str) -> None:
    """GNOME のカスタムショートカットに登録する。keys は、登録の場所とキー。"""
    for path, key in keys.items():
        for k, v in (("name", "my-voice-input"), ("binding", key), ("command", command)):
            gsettings("set", f"{MEDIA_KEYS}.custom-keybinding:{path}", k, v)
    gsettings("set", MEDIA_KEYS, "custom-keybindings", str([p for p in shortcuts() if p not in keys] + list(keys)))


def exit_on_signals() -> None:
    """端末を閉じたときや止められたときも、後始末（キーの登録を消すなど）をして終わる。最初のスレッドから呼ぶ。"""
    if sys.platform == "linux":
        for s in (signal.SIGTERM, signal.SIGHUP):
            signal.signal(s, lambda *_: sys.exit(0))


def listen(name: str, trigger) -> None:
    """録音のキーを GNOME に登録し、押されたら trigger に伝える。"""
    key, pipe = gnome_key(name), pipe_path()
    pipe.unlink(missing_ok=True)
    os.mkfifo(pipe, 0o600)
    fd = os.open(pipe, os.O_RDWR | os.O_NONBLOCK)

    register({SHORTCUT: key} | ({ULANZI: ulanzi.KEY} if trigger.super_h else {}),
             f"""sh -c 'test -p "{pipe}" && echo 1<>"{pipe}"'""")
    taps = Taps(trigger, *(int(gsettings("get", KEYBOARD, k).split()[-1]) / 1000 for k in ("delay", "repeat-interval")))

    def watch() -> None:
        while True:
            if select.select([fd], [], [], 0.05)[0]:
                os.read(fd, 4096)
                taps.tap(time.monotonic())
            else:
                taps.tick(time.monotonic())

    threading.Thread(target=watch, daemon=True).start()


def press(keys: str) -> None:
    """「ctrl+v」のようなキーを、今使っている画面に送る。"""
    from jeepney import DBusAddress, MessageType, new_method_call
    from jeepney.io.blocking import open_dbus_connection

    codes = [KEYSYMS.get(k) or ord(k) for k in keys.lower().split("+")]
    with open_dbus_connection(bus="SESSION") as bus:  # 閉じると、遠隔操作も終わる
        def call(path: str, interface: str, method: str, *args):
            reply = bus.send_and_get_reply(new_method_call(DBusAddress(path, REMOTE, interface), method, *args), timeout=5)
            if reply.header.message_type == MessageType.error:
                raise RuntimeError(f"貼り付けのキーを送れません: {reply.body}")
            return reply.body

        path = call("/org/gnome/Mutter/RemoteDesktop", REMOTE, "CreateSession")[0]
        call(path, f"{REMOTE}.Session", "Start")
        for c, down in [(c, True) for c in codes] + [(c, False) for c in reversed(codes)]:
            call(path, f"{REMOTE}.Session", "NotifyKeyboardKeysym", "ub", (c, down))
        time.sleep(0.05)  # 送ったキーが届く前に終わらないようにする
        call(path, f"{REMOTE}.Session", "Stop")
