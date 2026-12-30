"""macOS（Apple シリコン）で使うための部分。キーの見張り、貼り付け、許可、常駐するアプリ（.app）。

pynput は使わない。キー配列を調べる処理が、macOS では主スレッドのほかで動くと強制終了することがあるため。
"""
from __future__ import annotations

import os
import plistlib
import shlex
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

APP_NAME = "my-voice-input"
BUNDLE_ID = "com.citruscosmos.my-voice-input"
APP = Path.home() / "Applications" / f"{APP_NAME}.app"
AGENT = Path.home() / "Library" / "LaunchAgents" / f"{BUNDLE_ID}.plist"
KEYS = {  # キーの番号（Carbon の kVK_…）
    "f1": 122, "f2": 120, "f3": 99, "f4": 118, "f5": 96, "f6": 97, "f7": 98, "f8": 100, "f9": 101, "f10": 109, "f11": 103, "f12": 111,
    "f13": 105, "f14": 107, "f15": 113, "f16": 106, "f17": 64, "f18": 79, "f19": 80, "f20": 90, "esc": 53,
    "cmd_r": 54, "cmd": 55, "shift": 56, "alt": 58, "ctrl": 59, "shift_r": 60, "alt_r": 61, "ctrl_r": 62, "v": 9}
NAMES = {code: name for name, code in KEYS.items()}
# 修飾キーは、押したときも離したときも同じ知らせが来る。左右を区別するビットで、押しているかを見分ける（IOLLEvent.h の NX_DEVICE…）
SIDE = {"ctrl": 0x1, "shift": 0x2, "shift_r": 0x4, "cmd": 0x8, "cmd_r": 0x10, "alt": 0x20, "alt_r": 0x40, "ctrl_r": 0x2000}
RESTARTED = "VOICE_INPUT_RESTARTED"  # 許可を反映するために、自分で起動し直した印
OURS = 0x6D7669  # 自分が送ったキーに付ける印
PERMISSION = ("macOS の「システム設定」→「プライバシーとセキュリティ」→「アクセシビリティ」で、{} をオンにしてください"
              "（録音のキーを受け取り、文字を貼り付けるために使います）。")


def active() -> bool:
    return sys.platform == "darwin"


def in_app() -> bool:
    """.app として動いているか（ターミナルからの実行ではないか）。"""
    return os.environ.get("VOICE_INPUT_APP") == "1"


def allowed(ask: bool = False) -> bool:
    """キーの受け取りと貼り付けの許可があるか。ask なら、なければ macOS の案内を出す。"""
    from ApplicationServices import AXIsProcessTrustedWithOptions, kAXTrustedCheckOptionPrompt

    return bool(AXIsProcessTrustedWithOptions({kAXTrustedCheckOptionPrompt: ask}))


def allowed_now() -> bool:
    """今の許可を、新しいプロセスで調べる。動いているプロセスには、あとから出した許可が反映されないことがある。"""
    code = "import sys; from ApplicationServices import AXIsProcessTrusted; sys.exit(not AXIsProcessTrusted())"
    return subprocess.run([sys.executable, "-c", code], capture_output=True).returncode == 0


def listen(on_press, on_release, wanted=None, say=lambda text: None) -> None:
    """キーの上げ下げを見張り続ける。wanted（録音のキー）は、使っているアプリに渡さない。許可が出るまで待ち、経過を say で知らせる。"""
    import Quartz as Q

    def seen(_proxy, kind, event, _ref):
        if kind in (Q.kCGEventTapDisabledByTimeout, Q.kCGEventTapDisabledByUserInput):  # 重いときに macOS が止めることがある
            Q.CGEventTapEnable(tap, True)
            return event
        if Q.CGEventGetIntegerValueField(event, Q.kCGEventSourceUserData) == OURS:
            return event
        code = Q.CGEventGetIntegerValueField(event, Q.kCGKeyboardEventKeycode)
        name = NAMES.get(code, f"vk:{code}")
        if kind == Q.kCGEventFlagsChanged:
            down = bool(Q.CGEventGetFlags(event) & SIDE.get(name, 0))
        else:
            down = kind == Q.kCGEventKeyDown
        (on_press if down else on_release)(SimpleNamespace(name=name))
        return None if name == wanted and kind != Q.kCGEventFlagsChanged else event

    mask = Q.CGEventMaskBit(Q.kCGEventKeyDown) | Q.CGEventMaskBit(Q.kCGEventKeyUp) | Q.CGEventMaskBit(Q.kCGEventFlagsChanged)
    waited = 0
    while not (tap := Q.CGEventTapCreate(Q.kCGSessionEventTap, Q.kCGHeadInsertEventTap, Q.kCGEventTapOptionDefault, mask, seen, None)):
        waited += 1
        if waited % 3 == 0 and in_app() and RESTARTED not in os.environ and allowed_now():
            say("アクセシビリティの許可を反映するため、起動し直します。")
            os.environ[RESTARTED] = "1"  # くり返さない
            os.execv(sys.executable, sys.orig_argv)
        time.sleep(1)
    if waited:
        say("録音のキーを受け取れるようになりました。")
    Q.CFRunLoopAddSource(Q.CFRunLoopGetCurrent(), Q.CFMachPortCreateRunLoopSource(None, tap, 0), Q.kCFRunLoopCommonModes)
    Q.CGEventTapEnable(tap, True)
    Q.CFRunLoopRun()


def start_listening(on_press, on_release, wanted=None, say=lambda text: None) -> None:
    threading.Thread(target=listen, args=(on_press, on_release, wanted, say), daemon=True).start()


def press_keys(keys: str) -> None:
    """「cmd+v」の形のキーを送る。"""
    import Quartz as Q

    if not allowed():
        raise PermissionError(PERMISSION.format(APP_NAME if in_app() else "ターミナル"))
    *mods, key = keys.lower().split("+")
    masks = {"cmd": Q.kCGEventFlagMaskCommand, "shift": Q.kCGEventFlagMaskShift, "alt": Q.kCGEventFlagMaskAlternate, "ctrl": Q.kCGEventFlagMaskControl}
    if key not in KEYS or not set(mods) <= set(masks):
        raise ValueError(f"このキーは送れません: {keys}（例: cmd+v）")
    for down in (True, False):
        event = Q.CGEventCreateKeyboardEvent(None, KEYS[key], down)
        Q.CGEventSetFlags(event, sum(masks[m] for m in mods))
        Q.CGEventSetIntegerValueField(event, Q.kCGEventSourceUserData, OURS)
        Q.CGEventPost(Q.kCGHIDEventTap, event)
        time.sleep(0.01)


def on_main(work, *args) -> None:
    """画面の部品は、macOS では主スレッドから変える。"""
    from PyObjCTools import AppHelper

    AppHelper.callAfter(work, *args)


def check_key(name: str) -> None:
    if name not in KEYS and not name.startswith("vk:"):
        sys.exit(f"録音のキー「{name}」は、macOS では使えません。f1〜f20、alt_r（右 Option）、cmd_r、ctrl_r、または「voice-input keys」で調べた名前を設定の key に書いてください。")


def script(program: Path) -> str:
    """アプリの中身（AppleScript）。常駐を始め、終わったら自分も終わる。アプリの終了やログアウトのときは、常駐も終える。

    許可がアプリのものになるように、常駐はこのアプリの子として動かす。シェルの実行ファイルにすると、許可の相手が python になる。
    """
    text = f"VOICE_INPUT_APP=1 LC_ALL=en_US.UTF-8 {shlex.quote(str(program))} --stay >/dev/null 2>&1 & echo $!"
    text = text.replace("\\", "\\\\").replace('"', '\\"')
    return f'''property pid : ""
on run
	set pid to do shell script "{text}"
end run
on idle
	try
		do shell script "kill -0 " & pid
	on error
		quit
	end try
	return 3
end idle
on quit
	try
		do shell script "kill " & pid
	end try
	continue quit
end quit
'''


def make_app(program: Path, picture) -> bool:
    """常駐するアプリを ~/Applications に作る。作り直したら True。

    作り直すと macOS の許可が外れるので、中身が変わらないときは、そのまま使う。
    """
    source = script(program)
    info = APP / "Contents" / "Info.plist"
    try:
        if plistlib.loads(info.read_bytes()).get("VoiceInputScript") == source:
            return False
    except (OSError, plistlib.InvalidFileException):
        pass
    old = APP.exists()
    shutil.rmtree(APP, ignore_errors=True)
    APP.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["/usr/bin/osacompile", "-s", "-o", str(APP), "-e", source], check=True, capture_output=True)
    data = plistlib.loads(info.read_bytes())
    data.pop("CFBundleIconName", None)  # 既定の絵ではなく、下で置く絵を使う
    data.update(CFBundleIdentifier=BUNDLE_ID, CFBundleName=APP_NAME, CFBundleDisplayName=APP_NAME, LSUIElement=True, VoiceInputScript=source,
                NSMicrophoneUsageDescription="話した声を、この Mac の中で文字にするために使います。声は外に送りません。")
    info.write_bytes(plistlib.dumps(data))
    picture.resize((512, 512)).save(APP / "Contents" / "Resources" / "applet.icns")
    subprocess.run(["/usr/bin/codesign", "--force", "--deep", "--sign", "-", str(APP)], check=True, capture_output=True)
    if old:  # 前のアプリへの許可は、作り直すと効かないのに一覧に残る。消して、もう一度たずねさせる
        for service in ("Accessibility", "Microphone"):
            subprocess.run(["/usr/bin/tccutil", "reset", service, BUNDLE_ID], capture_output=True)
    return True


def open_app() -> None:
    subprocess.run(["/usr/bin/open", "-g", str(APP)], check=True)


def autostart(on: bool) -> None:
    if not on:
        return AGENT.unlink(missing_ok=True)
    AGENT.parent.mkdir(parents=True, exist_ok=True)
    AGENT.write_bytes(plistlib.dumps({"Label": BUNDLE_ID, "ProgramArguments": ["/usr/bin/open", "-g", str(APP)], "RunAtLoad": True}))


def hide_from_dock() -> None:
    """アイコンだけのアプリとして動かす。"""
    from AppKit import NSApplication, NSApplicationActivationPolicyAccessory

    NSApplication.sharedApplication().setActivationPolicy_(NSApplicationActivationPolicyAccessory)
