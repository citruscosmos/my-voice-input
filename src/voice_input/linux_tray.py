"""Linux の通知領域のアイコンと通知。GNOME（Ubuntu）や KDE が使う StatusNotifierItem に、D-Bus で直接つなぐ。

pystray の Linux 版は、GTK の部品をアプリの中に入れるか、古い方式（XEmbed）を使うかになるので使わない。
"""
from __future__ import annotations

import os
import queue

from jeepney import DBusAddress, HeaderFields, MessageType, new_error, new_method_call, new_method_return, new_signal
from jeepney.io.blocking import open_dbus_connection

APP = "my-voice-input"
ITEM, MENU = "/StatusNotifierItem", "/MenuBar"
ITEM_IF, MENU_IF = "org.kde.StatusNotifierItem", "com.canonical.dbusmenu"
WATCHER = "org.kde.StatusNotifierWatcher"
BUS = DBusAddress("/org/freedesktop/DBus", "org.freedesktop.DBus", "org.freedesktop.DBus")
NOTICE = DBusAddress("/org/freedesktop/Notifications", "org.freedesktop.Notifications", "org.freedesktop.Notifications")


def pixels(image) -> list:
    """D-Bus で渡す画像（幅、高さ、ARGB の並び）。"""
    r, g, b, a = image.convert("RGBA").split()
    from PIL import Image

    return [(*image.size, Image.merge("RGBA", (a, r, g, b)).tobytes())]


class Icon:
    """pystray.Icon のうち、このアプリが使う部分と同じ使い方ができる。D-Bus とのやりとりは run のスレッドだけで行う。"""

    def __init__(self, image, title: str, items: list):
        self._image, self._title, self.items = image, title, items  # items は（表示名、選ばれたときにすること）
        self.name = f"org.kde.StatusNotifierItem-{os.getpid()}-1"
        self.jobs: queue.Queue = queue.Queue()  # ほかのスレッドから頼まれた送信。None で終わる
        self.visible = True

    @property
    def icon(self): return self._image

    @icon.setter
    def icon(self, image) -> None:
        self._image = image
        self.jobs.put(new_signal(DBusAddress(ITEM, interface=ITEM_IF), "NewIcon"))

    @property
    def title(self): return self._title

    @title.setter
    def title(self, title: str) -> None:
        self._title = title
        self.jobs.put(new_signal(DBusAddress(ITEM, interface=ITEM_IF), "NewTitle"))
        self.jobs.put(new_signal(DBusAddress(ITEM, interface=ITEM_IF), "NewToolTip"))

    def notify(self, message: str, title: str) -> None:
        self.jobs.put(new_method_call(NOTICE, "Notify", "susssasa{sv}i", (APP, 0, "audio-input-microphone", title, message, [], {}, -1)))

    def stop(self) -> None:
        self.jobs.put(None)

    def run(self, setup) -> None:
        with open_dbus_connection(bus="SESSION") as bus:
            bus.send(new_method_call(BUS, "RequestName", "su", (self.name, 4)))
            # 通知領域があとから動き出したとき（ログイン直後など）や、動き直したときに、もう一度登録する
            bus.send(new_method_call(BUS, "AddMatch", "s", (
                f"type='signal',sender='org.freedesktop.DBus',member='NameOwnerChanged',arg0='{WATCHER}'",)))
            self._register(bus)
            setup(self)
            while True:
                while not self.jobs.empty():
                    job = self.jobs.get()
                    if job is None:
                        return
                    bus.send(job)
                try:
                    msg = bus.receive(timeout=0.1)
                except TimeoutError:
                    continue
                kind, f = msg.header.message_type, msg.header.fields
                if kind == MessageType.signal and f.get(HeaderFields.member) == "NameOwnerChanged" and msg.body[2]:
                    self._register(bus)
                elif kind == MessageType.method_call:
                    bus.send(self.answer(msg))

    def _register(self, bus) -> None:
        bus.send(new_method_call(DBusAddress("/StatusNotifierWatcher", WATCHER, WATCHER), "RegisterStatusNotifierItem", "s", (self.name,)))

    def answer(self, msg):
        """通知領域からの問い合わせへの返事。"""
        f = msg.header.fields
        path, interface, member = f.get(HeaderFields.path), f.get(HeaderFields.interface), f.get(HeaderFields.member)
        if interface == "org.freedesktop.DBus.Properties" and member in ("Get", "GetAll"):
            values = self.properties(path)
            if member == "GetAll":
                return new_method_return(msg, "a{sv}", (values,))
            if msg.body[1] in values:
                return new_method_return(msg, "v", (values[msg.body[1]],))
        elif interface == "org.freedesktop.DBus.Peer" and member == "Ping":
            return new_method_return(msg)
        elif path == MENU and interface == MENU_IF:
            reply = self.menu(member, msg.body)
            if reply:
                return new_method_return(msg, *reply)
        elif path == ITEM and interface == ITEM_IF:
            return new_method_return(msg)  # 左クリックなど。メニューだけを使うので、何もしない
        return new_error(msg, "org.freedesktop.DBus.Error.UnknownMethod")

    def properties(self, path: str) -> dict:
        if path == MENU:
            return {"Version": ("u", 3), "TextDirection": ("s", "ltr"), "Status": ("s", "normal"), "IconThemePath": ("as", [])}
        return {
            "Category": ("s", "ApplicationStatus"), "Id": ("s", APP), "Title": ("s", self._title), "Status": ("s", "Active"),
            "WindowId": ("i", 0), "IconName": ("s", ""), "IconPixmap": ("a(iiay)", pixels(self._image)), "IconThemePath": ("s", ""),
            "OverlayIconName": ("s", ""), "OverlayIconPixmap": ("a(iiay)", []), "AttentionIconName": ("s", ""),
            "AttentionIconPixmap": ("a(iiay)", []), "AttentionMovieName": ("s", ""),
            "ToolTip": ("(sa(iiay)ss)", ("", [], self._title, "")), "ItemIsMenu": ("b", True), "Menu": ("o", MENU),
        }

    def entry(self, i: int) -> dict:
        if i == 0:
            return {"children-display": ("s", "submenu")}
        return {"label": ("s", self.items[i - 1][0]), "enabled": ("b", True), "visible": ("b", True)}

    def menu(self, member: str, body):
        ids = range(1, len(self.items) + 1)
        if member == "GetLayout":
            rows = [("(ia{sv}av)", (i, self.entry(i), [])) for i in ids] if body[0] == 0 else []
            return "u(ia{sv}av)", (1, (body[0], self.entry(body[0]), rows))
        if member == "GetGroupProperties":
            return "a(ia{sv})", ([(i, self.entry(i)) for i in body[0] or [0, *ids] if 0 <= i <= len(self.items)],)
        if member == "GetProperty" and 0 <= body[0] <= len(self.items) and body[1] in self.entry(body[0]):
            return "v", (self.entry(body[0])[body[1]],)
        if member in ("Event", "EventGroup"):
            for i, event, *_ in [body] if member == "Event" else body[0]:
                if event == "clicked" and i in ids:
                    self.items[i - 1][1]()
            return ("ai", ([],)) if member == "EventGroup" else (None, ())
        if member == "AboutToShow":
            return "b", (False,)
        if member == "AboutToShowGroup":
            return "aiai", ([], [])
        return None
