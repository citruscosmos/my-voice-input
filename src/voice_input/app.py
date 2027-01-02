"""キーで録音し、登録した人の声なら文字にして、入力中のアプリに貼り付ける。

  voice-input install          モデルを取得する（最初に 1 回）
  voice-input enroll           声を登録する（最初に 1 回）
  voice-input mics             どのマイクに声が届いているかを調べる
  voice-input keys             押したキーの名前を表示する（音声キーを調べる）
  voice-input                  この画面で音声入力を始める
  voice-input autostart on     ログイン時に、画面なしで自動で起動する（off でやめる）
  voice-input-tray             画面なしで常駐する
  voice-input version          今の版と、更新の内容が載っている場所を表示する
"""
from __future__ import annotations

import atexit
import collections
import os
import queue
import socket
import sys
import threading
import time
import tomllib
from pathlib import Path

import numpy as np

from . import RELEASES, mac, ulanzi, version, wayland
from .engine import RATE, Engine, loudness, phrases
from .terms import merge_words

HOME = Path(os.environ.get("VOICE_INPUT_HOME") or Path.home() / ".voice-input")
DEFAULT_CONFIG = """\
# 録音のキー。名前は「voice-input keys」で調べる。
# 短く押すと録音を始め、もう一度押すと終わる。長く押すと、押している間だけ録音する。
key = "f8"
# Ulanzi デバイスモード（Linux だけ）。true にすると、上の key に加えて、AU05 の音声キーが送る Super+H でも録音する。
ulanzi = false
# 録音の始めと終わりに音を鳴らす（Windows）。
sound = true
# 貼り付けに使うキー。Linux の端末では "ctrl+shift+v" でないと入らない。入らないアプリがあれば "ctrl+v" を試す。
paste = "ctrl+v"
# 声の近さのしきい値。他人の声が入るなら上げ、自分の声が捨てられるなら下げる。
threshold = 0.60
# 使うマイク（名前の一部）。空なら OS の既定のマイク。
microphone = ""
threads = 4
"""
if sys.platform == "linux":  # 端末にも、ブラウザーなどにも入るキーを、最初の設定にする
    DEFAULT_CONFIG = DEFAULT_CONFIG.replace('paste = "ctrl+v"', 'paste = "ctrl+shift+v"')
elif mac.active():
    DEFAULT_CONFIG = DEFAULT_CONFIG.replace('paste = "ctrl+v"', 'paste = "cmd+v"')
FREED = HOME / "freed-shortcuts.json"  # 動いている間だけ外した、GNOME のショートカット
HOLD_SECONDS = 0.4  # これより長く押したら「押している間だけ」とみなす
MAX_SECONDS = 300
SILENT_SECONDS = 5  # 録音を始めてこの秒数、音が 1 つも届かなければやめる
NO_MIC_PERMISSION = "マイクの音が無音です。「システム設定」→「プライバシーとセキュリティ」→「マイク」で、このアプリ（ターミナルで使うときはターミナル）がオンかを確かめ、オンにしたら起動し直してください"
NO_SOUND = "マイクから音が届いていません。マイクや受信機を挿し直してください"
ENROLL_SECONDS = 1.5  # 登録の録音に必要な長さ
BUILTIN_WORDS = Path(__file__).with_name("words-default.txt").read_text(encoding="utf-8")
DEFAULT_WORDS = """\
# 自分の用語。1 行に 1 語、「表記=読み,読み」。保存すると次の録音から反映される。
# 直らない語は、実際に出た間違った文字（例: システムd）も読みに足す。普通に使う言葉は足さない。
# よくある開発の用語は最初から入っている（アプリの voice_input/words-default.txt）。使わないものは「-表記」と書く。
# アイコンのメニューの「用語を直す・教える」なら、画面で登録できる。
"""
ENROLL_TEXTS = [
    "今日は朝から天気がよかったので、少し遠くの公園まで歩いてみました。",
    "この作業が終わったら、結果をまとめて報告してください。",
    "新しい機能を追加する前に、今のテストが全部通ることを確かめます。",
    "すみません、さっきの説明をもう一度、最初からお願いできますか。",
    "来週の火曜日の午後三時から、一時間ほど打ち合わせをしましょう。",
    "ファイルの名前を変えて、別のフォルダに保存しておいてください。",
]


def key_name(key) -> str:
    """pynput のキーを設定ファイルに書ける名前にする。名前のないキーは番号（vk:123）。"""
    name = getattr(key, "name", None)
    if name:
        return name
    char = getattr(key, "char", None)
    if char and char.isprintable():
        return char.lower()
    return f"vk:{getattr(key, 'vk', None)}"


class Recording:
    """1 回ぶんの録音。録音中でも audio() でそこまでの音を取り出せる。"""

    def __init__(self):
        self._parts: list[np.ndarray] = []
        self.ready = threading.Event()  # 音が届き始めた（または開けなかった）
        self.done = threading.Event()
        self.device = ""
        self.error = ""

    def add(self, x: np.ndarray) -> None:
        self._parts.append(x)

    def audio(self) -> np.ndarray:
        parts = list(self._parts)
        return np.concatenate(parts) if parts else np.zeros(0, "float32")


def microphones() -> list[tuple[int, str, bool]]:
    """使えるマイクの（番号、名前、既定か）。同じマイクが別の方式で重なって出るので、既定の方式だけにする。"""
    import sounddevice as sd

    default = sd.query_devices(kind="input")
    return [
        (d["index"], d["name"], d["index"] == default["index"])
        for d in sd.query_devices()
        if d["max_input_channels"] > 0 and d["hostapi"] == default["hostapi"]
    ]


def choose_microphone(name: str) -> tuple[int, str]:
    found = [(i, n) for i, n, default in microphones() if (name.lower() in n.lower() if name else default)]
    if not found:
        raise RuntimeError(f"マイクが見つかりません: {name or '既定のマイク'}")
    return found[0]


class Recorder:
    """録音のたびにマイクを開き、終わったら閉じる。

    開いたままにすると、マイクの休止や抜き差し、既定のマイクの変更のあと、音が届かなくなる。
    """

    _device = threading.Lock()  # 前の録音が閉じ終わってから、次を開く。音の仕組みはプロセスに 1 つなので共有する

    def __init__(self, microphone: str = "", on_ready=lambda: None):
        self.microphone, self.on_ready = microphone, on_ready
        self._now: Recording | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> Recording:
        rec = self._now = Recording()
        # キーの見張りを止めないよう、開くのは別のスレッドで行う
        self._thread = threading.Thread(target=self._capture, args=(rec,), daemon=True)
        self._thread.start()
        return rec

    def stop(self) -> None:
        now, self._now = self._now, None
        if now:
            now.done.set()

    def close(self) -> None:
        """録音を終え、マイクを閉じ終わるまで待つ。閉じる途中でプログラムを終えると、止まることがある。"""
        self.stop()
        if self._thread:
            self._thread.join(5)

    def _capture(self, rec: Recording) -> None:
        import sounddevice as sd

        def callback(data, *_):
            if rec.done.is_set():
                return
            rec.add(data[:, 0].copy())
            if not rec.ready.is_set():
                rec.ready.set()
                self.on_ready()

        with self._device:
            try:
                sd._terminate()  # つなぎ直したマイクや、変わった既定のマイクを見つけるため、一覧を取り直す
                sd._initialize()
                index, rec.device = choose_microphone(self.microphone)
                with sd.InputStream(samplerate=RATE, channels=1, dtype="float32", device=index, callback=callback):
                    rec.done.wait()
            except Exception as e:
                rec.error = f"マイクを開けません: {e}"
                rec.ready.set()


class Trigger:
    """キーの上げ下げを録音の開始・終了に変える。

    短く押す: 開始し、もう一度押すと終了。長く押す: 押している間だけ録音。押し続けたときの連打は無視する。
    """

    def __init__(self, key: str, recorder, on_start, on_stop=lambda: None, clock=time.monotonic, super_h: bool = False):
        self.key, self.recorder, self.clock, self.super_h = key, recorder, clock, super_h
        self.held: set[str] = set()  # 今押している修飾キー
        self.name = ""  # 今押している録音のキー
        self.on_start, self.on_stop = on_start, on_stop
        self.down = self.recording = False
        self.since = 0.0

    def press(self, key) -> None:
        name = key_name(key)
        if name in ulanzi.MODIFIERS:
            self.held.add(name)
        chord = self.super_h and name == "h" and self.held and self.held <= ulanzi.SUPER
        if (name == self.key or chord) and not self.down:
            self.name = name
            self.pressed()

    def pressed(self) -> None:
        self.down = True
        if self.recording:
            self.stop()
        else:
            self.recording, self.since = True, self.clock()
            self.on_start(self.recorder.start())

    def release(self, key) -> None:
        name = key_name(key)
        self.held.discard(name)
        if name == self.name and self.down:
            self.released(self.clock() - self.since >= HOLD_SECONDS)

    def released(self, held: bool) -> None:
        self.down = False
        if self.recording and held:
            self.stop()

    def using_super(self) -> bool:
        """Super を押しているか、Super+H の h をまだ離していない。"""
        return self.super_h and bool(self.held & ulanzi.SUPER or (self.down and self.name == "h"))

    def wait_super(self) -> None:
        """Super+H で終えたとき、Super を離すまで待つ。押したまま貼り付けると、別のショートカットになる。"""
        until = time.monotonic() + 2
        while self.using_super() and time.monotonic() < until:
            time.sleep(0.02)

    def stop(self) -> None:
        self.recording = False
        self.on_stop()  # 先に知らせる。あとにすると、結果が出たあとの「待機中」を上書きしうる
        self.recorder.stop()


def process(engine: Engine, rec: Recording, on_limit=lambda: None):
    """録音しながら先に処理を進め、録音が終わったら結果と、終わってからの待ち時間を返す。"""
    utt, started = engine.begin(), time.monotonic()
    while not rec.done.wait(0.1):
        audio = rec.audio()
        utt.feed(audio)
        seconds = time.monotonic() - started
        # マイクを開けなかった、開けたのに音が届かない（話しても無駄になるので早く知らせる）、または止め忘れ
        if rec.error or (not len(audio) and seconds > SILENT_SECONDS) or max(len(audio) / RATE, seconds) > MAX_SECONDS:
            on_limit()
    released = time.perf_counter()
    audio = rec.audio()
    result = utt.finish(audio)
    return result, len(audio) / RATE, time.perf_counter() - released


def press_keys(keys: str) -> None:
    if wayland.active():
        return wayland.press(keys)
    if mac.active():
        return mac.press_keys(keys)
    from pynput.keyboard import Controller, Key

    k, parts = Controller(), [getattr(Key, p, p) for p in keys.split("+")]
    for p in parts:
        k.press(p)
    for p in reversed(parts):
        k.release(p)


def paste(text: str, keys: str) -> None:
    """クリップボード経由で貼り付け、元の文字を戻す。"""
    import pyperclip

    if mac.active():
        os.environ["LC_ALL"] = "en_US.UTF-8"  # ないと、pbcopy・pbpaste が日本語を化けさせる
    try:
        old = pyperclip.paste()
    except pyperclip.PyperclipException:
        old = ""
    try:
        pyperclip.copy(text)
        time.sleep(0.05)
        press_keys(keys)
        time.sleep(0.3)  # 貼り付け先が読み終わるのを待つ
    finally:
        pyperclip.copy(old)


def load_config() -> dict:
    HOME.mkdir(mode=0o700, parents=True, exist_ok=True)  # 声の特徴を、ほかの利用者から読めないようにする（Linux）
    for name, text in (("config.toml", DEFAULT_CONFIG), ("words.txt", DEFAULT_WORDS)):
        if not (HOME / name).exists():
            (HOME / name).write_text(text, encoding="utf-8")
    return tomllib.loads(DEFAULT_CONFIG) | tomllib.loads((HOME / "config.toml").read_text(encoding="utf-8-sig"))


def make_engine(cfg: dict) -> Engine:
    if not (HOME / "models").is_dir():
        sys.exit(f"モデルがありません: {HOME / 'models'}。先に「voice-input install」を実行してください。")
    sys.path.insert(0, str(HOME / "haas-asr"))
    print("モデルを読み込んでいます…", flush=True)
    return Engine(HOME / "models", threads=cfg["threads"], threshold=cfg["threshold"])


def clip_problem(x: np.ndarray) -> str:
    """登録に使えない録音なら、その理由。"""
    if len(x) < ENROLL_SECONDS * RATE:
        return "録音が短すぎます"
    return "声が届いていません" if loudness(x) < -55 else ""


def trim(x: np.ndarray) -> np.ndarray:
    """読み始める前と、読み終わったあとの無音を落とす。"""
    spans = phrases(x)
    return x[spans[0][0] : spans[-1][1]] if spans else x


def show_progress(done: float, left: float) -> None:
    """声の解析の進み具合（0〜1）と、残りの秒数の見込み。"""
    if not sys.stdout.isatty():
        if done in (0, 1):
            print("声を解析しています…" if not done else "解析が終わりました。", flush=True)
        return
    bar = "#" * int(done * 20)
    note = "完了" if done == 1 else f"残り 約 {left:.0f} 秒" if left >= 1 else "もう少しです"
    print(f"\r声を解析しています [{bar:-<20}] {done:4.0%}  {note}        ", end="\n" if done == 1 else "", flush=True)


def enroll(cfg: dict) -> None:
    engine, rec, clips = make_engine(cfg), Recorder(cfg["microphone"]), []
    print("ほかの人の声や動画の音がない状態で行ってください。録音は保存しません。")
    print("文が出たら、そのまま声に出して読み、読み終わったら Enter を押してください（全部で 6 つ）。")
    for i, text in enumerate(ENROLL_TEXTS, 1):
        while True:
            clip = rec.start()  # 音が届き始めてから文を出すので、出たらすぐ読んでよい
            if not clip.ready.wait(5) or clip.error:
                sys.exit(clip.error or NO_SOUND + "。直らなければ「voice-input mics」で確かめてください。")
            input(f"\n[{i}/{len(ENROLL_TEXTS)}] {text}\n  ● 録音中です。読み終わったら Enter ")
            rec.close()
            voice = trim(clip.audio())
            why = clip_problem(voice)
            if not why:
                break
            print(f"  {why}（マイク: {clip.device}）。もう一度読んでください。続くときは Ctrl+C でやめ、「voice-input mics」で確かめてください。")
        clips.append(voice)
    print()
    scores = engine.enroll(clips, show_progress)
    engine.save(HOME / "voice.npz")
    print("\n登録しました。録音ごとの声の近さ:", " ".join(f"{s:.2f}" for s in scores))
    if min(scores) < cfg["threshold"]:
        print(f"しきい値 {cfg['threshold']:.2f} を下回る録音があります。静かな場所での登録し直しをすすめます。")


def show_microphones() -> None:
    """マイクごとに 3 秒ずつ録り、声が届いているかを示す。録音は保存しない。"""
    print("マイクを 1 つずつ 3 秒ためします。最後まで、声を出し続けてください（例: 数を数える）。", flush=True)
    for _, name, default in microphones():
        rec = Recorder(name)
        clip = rec.start()
        clip.ready.wait(3)
        time.sleep(3)
        rec.close()
        level = loudness(clip.audio())
        result = clip.error or ("音が届かない" if not len(clip.audio()) else f"{level:.0f} dB  " + (
            "声が届いている" if level > -45 else "小さい" if level > -55 else "ほぼ無音"))
        print(f"  {name}{'（既定）' if default else ''}: {result}", flush=True)
    print('使うマイクを決めるには、設定の microphone にその名前の一部を書きます（例: microphone = "AU05"）。')


def show_keys() -> None:
    if wayland.active():
        sys.exit(f"Wayland では調べられません。設定の key には、f1〜f24、{'、'.join(wayland.KEY_NAMES)} を書けます。")
    if mac.active():
        if not mac.allowed(ask=True):
            print(mac.PERMISSION.format("ターミナル"), flush=True)
        done = threading.Event()
        print("調べたいキーを押してください（Esc で終了）。", flush=True)
        mac.start_listening(lambda k: print(" ", k.name, flush=True) or (done.set() if k.name == "esc" else None), lambda k: None)
        done.wait()
        return
    from pynput import keyboard

    print("調べたいキーを押してください（Esc で終了）。")
    with keyboard.Listener(on_press=lambda k: print(" ", key_name(k), flush=True) or key_name(k) != "esc") as li:
        li.join()


def check_ready(cfg: dict) -> None:
    """始められない状態なら、理由と直し方を示して終わる。"""
    if not (HOME / "voice.npz").exists():
        sys.exit("声が登録されていません。先に「voice-input enroll」を実行してください。")
    if wayland.active():
        wayland.check()
        wayland.gnome_key(cfg["key"].lower())
    if mac.active():
        mac.check_key(cfg["key"].lower())


def give_back() -> None:
    """GNOME に登録した録音のキーを消し、外したショートカットを戻す（Linux）。"""
    wayland.forget()
    ulanzi.restore(FREED)


class Service:
    """音声入力の本体。画面つき（run）と常駐（tray）の両方から使う。"""

    def __init__(self, cfg: dict, say, on_state=lambda state: None, on_nothing=lambda why: None):
        self.cfg, self.say, self.on_state, self.on_nothing = cfg, say, on_state, on_nothing
        check_ready(cfg)
        self.engine = make_engine(cfg)
        self.voice_time = self.words_time = None
        self.recent: collections.deque[str] = collections.deque(maxlen=10)  # 最近入力した文字。直して覚えさせるために、メモリーにだけ置く
        self.using = threading.Lock()  # 録音と認識は 1 つずつ行う
        self.reload_voice()
        self.reload_words()
        self.engine.warm_up()
        self.jobs: queue.Queue = queue.Queue()
        self.trigger = Trigger(cfg["key"].lower(), Recorder(cfg["microphone"], self._capturing), self.jobs.put, self._stopped)
        if sys.platform == "linux":
            give_back()  # 前に強制終了していたら、残ったものを片付ける
            atexit.register(give_back)
            if cfg["ulanzi"] and ulanzi.available():
                self.trigger.super_h = True
                ulanzi.free(FREED)
            elif cfg["ulanzi"]:
                say("Ulanzi デバイスモードは、GNOME（Ubuntu の標準の画面）だけで使えます。")
        if wayland.active():
            wayland.listen(self.trigger.key, self.trigger)
            return
        if mac.active():
            if not mac.allowed(ask=True):
                say(mac.PERMISSION.format(mac.APP_NAME if mac.in_app() else "ターミナル") + "オンにすると、そのまま使えます。")
            mac.start_listening(self.trigger.press, self.trigger.release, self.trigger.key, say)
            return
        if self.trigger.super_h:
            wayland.register({wayland.ULANZI: ulanzi.KEY}, "true")  # アプリに「h」が届かないようにする。押されたことは下で知る
        from pynput import keyboard

        keep_h = ulanzi.KeepH() if self.trigger.super_h else lambda on: None

        def press(key) -> None:
            self.trigger.press(key)
            keep_h(self.trigger.using_super())

        def release(key) -> None:
            self.trigger.release(key)
            keep_h(self.trigger.using_super())

        keyboard.Listener(on_press=press, on_release=release).start()

    def _capturing(self) -> None:
        """実際に音が届き始めたら知らせる（ここから話してよい）。"""
        if self.trigger.recording:
            self.on_state("recording")
            self._beep(880)

    def _stopped(self) -> None:
        self.on_state("working")
        self._beep(600)

    def reload_voice(self) -> None:
        """声が登録し直されていたら読み込む。"""
        now = (HOME / "voice.npz").stat().st_mtime
        if now != self.voice_time:
            self.engine.load(HOME / "voice.npz")
            self.voice_time = now

    def reload_words(self) -> None:
        """用語の一覧が保存し直されていたら読み込む。書き方に誤りがあれば、前の一覧を使い続ける。"""
        path = HOME / "words.txt"
        now = path.stat().st_mtime if path.exists() else 0
        if now == self.words_time:
            return
        self.words_time = now
        try:
            self.engine.set_words(merge_words(BUILTIN_WORDS, path.read_text(encoding="utf-8-sig") if now else ""))
        except ValueError as e:
            self.say(f"words.txt に誤りがあります: {e}")
            if self.engine.vocabulary is None:
                self.engine.set_words(merge_words(BUILTIN_WORDS))

    def _beep(self, hz: int) -> None:
        if self.cfg["sound"] and sys.platform == "win32":
            import winsound

            threading.Thread(target=winsound.Beep, args=(hz, 60), daemon=True).start()

    def hear(self, done, seconds: float, on_ready) -> str:
        """用語を教えるときの 1 回ぶん。録音し、用語の一覧を使わずに、聞こえた通りの文字を返す。"""
        from .page import listen

        if self.trigger.recording or not self.using.acquire(timeout=5):
            raise ValueError("音声入力の途中です。終わってから、もう一度押してください")
        try:
            self.on_state("recording")
            x = trim(listen(Recorder(self.cfg["microphone"], on_ready), done, seconds))
            self.on_state("working")
            return self.engine.write(x, words=False) if loudness(x) >= -55 else ""
        finally:
            self.using.release()
            self.on_state("recording" if self.trigger.recording else "ready")

    def step(self) -> None:
        """録音が始まるのを短く待ち、始まったら 1 回ぶんを処理する。"""
        try:
            rec = self.jobs.get(timeout=0.5)  # Windows で Ctrl+C を受け取るため、短く待つ
        except queue.Empty:
            return
        self.using.acquire()
        try:
            self.reload_voice()
            self.reload_words()
            r, seconds, wait = process(self.engine, rec, self.trigger.stop)
            if r.reason:
                why = rec.error or (NO_SOUND if seconds == 0 else r.reason)
                if mac.active() and seconds and not rec.audio().any():  # 許可がないと、macOS は無音を渡す
                    why = NO_MIC_PERMISSION
                level = f"{loudness(rec.audio()):.0f} dB" if seconds else "音なし"
                self.say(f"  （{why}。{seconds:.1f} 秒の声、{level}、声の近さ {r.similarity:.2f}、マイク: {rec.device}）")
                self.on_nothing(f"{why}（{seconds:.1f} 秒の声、声の近さ {r.similarity:.2f}）")
            else:
                text = " ".join(r.text.split())  # 改行を送ると、端末ではそのまま実行されてしまう
                self.recent.append(text)
                self.trigger.wait_super()
                paste(text, self.cfg["paste"])
                self.say(f"[{seconds:.1f} 秒の声、待ち {wait:.1f} 秒、声の近さ {r.similarity:.2f}]", text)
        except Exception as e:  # 1 回の失敗で止めない
            self.say(f"  失敗しました: {type(e).__name__}: {e}")
            self.on_nothing(f"失敗しました: {type(e).__name__}: {e}")
        finally:
            self.using.release()
            self.on_state("recording" if self.trigger.recording else "ready")


def only_one() -> socket.socket:
    """二重に起動して、同じ文字が 2 回入るのを防ぐ。"""
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", 18156))
    except OSError:
        sys.exit("音声入力はすでに動いています（常駐しているときは、通知領域のアイコンから終了できます）。")
    return s


def run(cfg: dict) -> None:
    wayland.exit_on_signals()
    lock = only_one()
    service = Service(cfg, lambda info, text="": print(f"  {text}  {info}" if text else info, flush=True))
    print(f"準備ができました。{cfg['key']} を短く押すと開始、もう一度押すと停止です。")
    print("長く押すと、押している間だけ録音します（終了は Ctrl+C）。", flush=True)
    with lock:
        while True:
            service.step()


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    try:
        if cmd == "install":
            from .install import main as install

            install()
        elif cmd == "autostart" and sys.argv[2:] in (["on"], ["off"]):
            from .tray import set_autostart

            set_autostart(sys.argv[2] == "on")
            print("ログイン時に自動で起動します。" if sys.argv[2] == "on" else "自動の起動をやめました。")
        elif cmd == "mics":
            show_microphones()
        elif cmd == "keys":
            show_keys()
        elif cmd in ("run", "enroll"):
            {"run": run, "enroll": enroll}[cmd](load_config())
        elif cmd in ("version", "--version"):
            print(f"my-voice-input {version()}\n更新の内容: {RELEASES}")
        elif cmd in ("help", "-h", "--help"):
            print(__doc__)
        else:
            sys.exit(__doc__)
    except KeyboardInterrupt:
        print("\n終了しました。")
