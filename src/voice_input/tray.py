"""画面なしで常駐し、通知領域のアイコンで状態を示す。灰: 待機、赤: 録音中、黄: 文字にしている。"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import RELEASES, mac, version, wayland
from .app import BUILTIN_WORDS, HOME, Recorder, Service, check_ready, give_back, load_config, only_one
from .page import Page

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
NAME = "VoiceInput"
APP_ID = "citruscosmos.my-voice-input"  # Windows がアプリを見分ける名前
APP_NAME = "my-voice-input"
STAY = "--stay"  # Linux と macOS で、端末と切り離したあとの自分に付ける印
COLORS = {"loading": "#4a90d9", "ready": "#8a8a8a", "recording": "#e02020", "working": "#e0b020"}
LABELS = {"loading": "準備中", "ready": "待機中", "recording": "録音中", "working": "文字にしています"}


def tray_program() -> Path:
    """常駐用の実行ファイル（voice-input と同じ場所に入る）。"""
    exe = Path(sys.argv[0]).resolve().with_name("voice-input-tray" + (".exe" if sys.platform == "win32" else ""))
    if not exe.exists():
        sys.exit("README の手順（uv tool install）でインストールしてから、もう一度実行してください。")
    return exe


def set_autostart(on: bool) -> None:
    if sys.platform == "linux":
        return autostart_linux(on)
    if mac.active():
        if on:
            mac.make_app(tray_program(), picture(COLORS["loading"]))
        return mac.autostart(on)
    if sys.platform != "win32":
        sys.exit("自動の起動は、Windows・macOS・Linux だけに対応しています。")
    import winreg

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
        if on:
            winreg.SetValueEx(k, NAME, 0, winreg.REG_SZ, f'"{tray_program()}"')
        else:
            try:
                winreg.DeleteValue(k, NAME)
            except FileNotFoundError:
                pass


def autostart_linux(on: bool) -> None:
    path = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "autostart" / f"{APP_NAME}.desktop"
    if not on:
        return path.unlink(missing_ok=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    # 端末がないので、常駐する側を直接起動する。始められないときは、通知と記録で知らせる
    path.write_text(f'''[Desktop Entry]
Type=Application
Name={APP_NAME}
Comment=登録した人の声だけを文字にする音声入力
Exec="{tray_program()}" {STAY}
Icon=audio-input-microphone
Terminal=false
''', encoding="utf-8")


def show_app_name() -> None:
    """通知の送り主を「Python」ではなく、このアプリの名前にする。アイコンを出す前に呼ぶ。"""
    if sys.platform != "win32":
        return
    import ctypes
    import winreg

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\AppUserModelId\{APP_ID}") as k:
        winreg.SetValueEx(k, "DisplayName", 0, winreg.REG_SZ, APP_NAME)
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)


def log(info: str, text: str = "") -> None:
    """動作の記録。話した内容（text）は残さない。"""
    path = HOME / "log.txt"
    if path.exists() and path.stat().st_size > 200_000:
        path.replace(HOME / "log-old.txt")
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {info.strip()}\n")


def picture(color: str):
    from PIL import Image, ImageDraw

    im = Image.new("RGBA", (64, 64))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((22, 6, 42, 38), 10, fill=color)
    d.arc((14, 18, 50, 50), 0, 180, fill=color, width=5)
    d.line((32, 50, 32, 60), fill=color, width=5)
    return im


def open_file(path: Path | str) -> None:
    if sys.platform == "win32":
        os.startfile(path)
    elif mac.active():  # .toml は開くアプリが決まっていないので、ファイルはテキストエディットで開く
        subprocess.Popen(["/usr/bin/open", *(["-t"] if isinstance(path, Path) else []), str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


def make_icon(image, title: str, items: list):
    if sys.platform == "linux":
        from .linux_tray import Icon

        return Icon(image, title, items)
    import pystray

    return pystray.Icon(NAME, image, title, pystray.Menu(*(pystray.MenuItem(label, act) for label, act in items)))


def start_in_background() -> None:
    """Linux と macOS: 始められるかを端末で確かめてから、端末と切り離して動かす。"""
    cfg = load_config()
    check_ready(cfg)
    only_one().close()
    if mac.active():
        mac.make_app(tray_program(), picture(COLORS["loading"]))
        mac.open_app()
        print("常駐を始めました。画面の右上のマイクのアイコンが、灰色になれば使えます（ターミナルは閉じて構いません）。")
        print("はじめて使うときは、macOS から 2 つの許可を求められます。\n  1. アクセシビリティ: 「システム設定」を開き、my-voice-input をオンにする\n  2. マイク: 「許可」を押す")
        print("終わるときは、アイコンのメニューの「終了」を選びます。")
        return
    subprocess.Popen([tray_program(), STAY], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("常駐を始めました。画面の右上のマイクのアイコンが、灰色になれば使えます（端末は閉じて構いません）。")
    print("終わるときは、アイコンのメニューの「終了」を選びます。")


def ask_microphone() -> None:
    """macOS のマイクの許可を、最初の録音のときではなく、始めたときに求めさせる。"""
    rec = Recorder()
    rec.start().ready.wait(5)
    rec.close()


def main() -> None:
    HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    if (sys.platform == "linux" or mac.active()) and STAY not in sys.argv:
        return start_in_background()
    if sys.stdout is None:  # 画面のない実行ファイルでは、表示の先がない
        sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")
    wayland.exit_on_signals()
    try:
        lock = only_one()
    except SystemExit as e:
        log(str(e))
        raise
    try:
        show_app_name()
    except OSError as e:  # 名前が出ないだけなので、続ける
        log(f"通知の名前を登録できませんでした: {e}")
    icons = {k: picture(c) for k, c in COLORS.items()}

    on_screen = mac.on_main if mac.active() else lambda work, *args: work(*args)

    def show(name: str) -> None:
        icon.icon, icon.title = icons[name], f"音声入力: {LABELS[name]}"
        icon.visible = True

    def state(name: str) -> None:
        on_screen(show, name)

    def notify(text: str, title: str) -> None:
        icon.notify(text, f"{APP_NAME}: {title}" if mac.active() else title)  # macOS では送り主の名前を変えられない

    pages: list[Page] = []  # 準備ができたら 1 つ入る

    def open_page() -> None:
        if pages:
            open_file(pages[0].url())
        else:
            notify("準備ができてから、もう一度選んでください", "まだ使えません")

    def work(icon) -> None:
        state("loading")
        try:
            service = Service(load_config(), log, state, lambda why: notify(why, "文字を入力しませんでした"))
            if mac.active():
                ask_microphone()
        except (Exception, SystemExit) as e:
            log(f"始められませんでした: {e}")
            notify(str(e), "音声入力を始められませんでした")
            time.sleep(10)
            on_screen(icon.stop)
            return
        pages.append(Page(service, HOME / "words.txt", BUILTIN_WORDS))
        state("ready")
        log("準備ができました")
        while True:
            service.step()

    if mac.active():
        mac.hide_from_dock()
    icon = make_icon(icons["loading"], "音声入力: 準備中", [
        ("用語を直す・教える", open_page),
        ("用語をファイルで編集", lambda: open_file(HOME / "words.txt")),
        ("設定を編集（起動し直すと反映）", lambda: open_file(HOME / "config.toml")),
        ("記録を見る", lambda: open_file(HOME / "log.txt")),
        (f"更新の内容を見る（今の版は {version()}）", lambda: open_file(RELEASES)),
        ("終了", lambda: icon.stop()),
    ])
    try:
        icon.run(setup=lambda i: threading.Thread(target=work, args=(i,), daemon=True).start())
    except Exception as e:
        log(f"止まりました: {type(e).__name__}: {e}")
    finally:
        if sys.platform == "linux":
            give_back()
        lock.close()
        os._exit(0)  # 録音とキーの見張りを残さず終える
