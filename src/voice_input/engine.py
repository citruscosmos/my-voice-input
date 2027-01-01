"""音声 → 文字。登録した人の声でなければ何も返さない。すべて CPU で動き、外部に送信しない。"""
from __future__ import annotations

import re
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

RATE = 16000
MIN_SECONDS = 0.4  # これより短い音は押し間違いとみなす
GATE_SECONDS = 4  # 声の判定に使う長さ。長くしても待ち時間が延びるだけ
SEGMENT_SECONDS = 4  # 話の途中で先に処理する区切りの、最短の長さ
LONGEST_SECONDS = 15  # 間がなくても、ここまでに区切る
PAUSE_SECONDS = 0.4
EDGE_SECONDS, EDGE_STEP = 1.5, 0.5  # 他人の声と続いたまとまりの端から、本人の声を探すときの長さと歩幅
TOO_SHORT = 0.5  # 声がこの秒数に満たないと、近さでは判定できない
# 短い声は、本人でも近さが低く出る。一部が本人と分かった録音で、短い区切りのしきい値を下げる幅（声の秒数、幅）
SHORT_MARGIN = ((0.6, 1.0, 1.5, 2.0, 3.0), (0.25, 0.17, 0.10, 0.05, 0.0))


@dataclass
class Result:
    text: str
    similarity: float
    reason: str = ""  # 空なら採用。それ以外は捨てた理由


def loudness(x: np.ndarray) -> float:
    """声の大きさ（dBFS）。20 ミリ秒ごとの音量の上位 1 割。"""
    f = x[: len(x) // 320 * 320].reshape(-1, 320)
    return float(20 * np.log10(np.quantile(np.sqrt((f**2).mean(1)), 0.9) + 1e-9)) if len(f) else -180.0


def levels(x: np.ndarray) -> np.ndarray:
    """20 ミリ秒ごとの音量（二乗平均）。"""
    return (x[: len(x) // 320 * 320].reshape(-1, 320) ** 2).mean(1)


def clearest(x: np.ndarray, seconds: float = GATE_SECONDS) -> np.ndarray:
    """いちばん声の大きい、続いた seconds 秒。"""
    n = int(seconds * RATE) // 320
    v = levels(x)
    if len(v) <= n:
        return x
    c = np.concatenate([[0.0], np.cumsum(v)])
    i = int(np.argmax(c[n:] - c[:-n])) * 320
    return x[i : i + n * 320]


def voiced_seconds(x: np.ndarray) -> float:
    """声の出ている長さ（大きい所から 20 dB 以内）。"""
    v = levels(x)
    return float((v > np.quantile(v, 0.9) * 10**-2.0).sum() * 0.02) if len(v) else 0.0


def phrases(x: np.ndarray) -> list[tuple[int, int]]:
    """間（PAUSE_SECONDS 以上）で分けた、声のある範囲。前後に 0.1 秒の余裕を付ける。"""
    v = levels(x)
    loud = np.flatnonzero(v > np.quantile(v, 0.9) * 10**-2.0) if len(v) else np.zeros(0, int)
    if not len(loud):
        return []
    gaps = np.flatnonzero(np.diff(loud) > PAUSE_SECONDS * 50)
    first, last = loud[np.r_[0, gaps + 1]], loud[np.r_[gaps, len(loud) - 1]]
    return [(max(0, int(a) - 5) * 320, min(len(x), (int(b) + 6) * 320)) for a, b in zip(first, last)]


def find_cut(x: np.ndarray) -> int | None:
    """話の途中の音から、先に処理してよい区切りの位置を返す。まだなければ None。"""
    v, first, w = levels(x), int(SEGMENT_SECONDS * 50), int(PAUSE_SECONDS * 50)
    if len(v) < first + w:
        return None
    c = np.concatenate([[0.0], np.cumsum(v)])
    quiet = (c[w:] - c[:-w]) / w  # 位置 i から PAUSE_SECONDS の平均
    pauses = np.flatnonzero(quiet[first:] < np.quantile(v, 0.9) * 10**-2.0)  # 声より 20 dB 以上小さい
    if len(pauses):
        return (first + int(pauses[0]) + w // 2) * 320
    if len(v) >= LONGEST_SECONDS * 50:
        return (first + int(np.argmin(quiet[first:])) + w // 2) * 320
    return None


# 文がまだ続く形（「流れ」「注意で」「しながら」など）。間があくと、認識はここにも「。」を付ける
_CONTINUES = re.compile(r"(て|で|に|を|が|は|も|と|の|へ|や|し|れ|り|き|え|け|せ|ば|たら|なら|ながら|けど|ども|から|ので)。$")


def join(parts: list[str]) -> str:
    """区切って書き起こした文字をつなぐ。文の途中で区切ったために付いた「。」は「、」に直す。"""
    parts = [p for p in parts if p]
    return "".join(_CONTINUES.sub(r"\1、", p) for p in parts[:-1]) + "".join(parts[-1:])


class Utterance:
    """1 回の発話。feed で録音の途中から先に処理を進め、finish で残りを処理して結果を返す。"""

    def __init__(self, engine: Engine):
        self.engine, self.pos, self.parts = engine, 0, []  # parts は（文字、声の近さ）
        self.after_other = False  # 直前の声が、ほかの人のものだったか

    def feed(self, x: np.ndarray) -> bool:
        """x は録音の最初から今まで。区切りを 1 つ処理したら True。"""
        cut = find_cut(x[self.pos :])
        if cut is None:
            return False
        self._part(x, self.pos + cut)
        return True

    def _part(self, x: np.ndarray, end: int) -> None:
        piece = x[self.pos : end]
        self.pos = end
        if len(piece) < MIN_SECONDS * RATE or loudness(piece) < -55:
            return
        spans, sim = self._mine(piece)
        if spans:
            only = np.zeros_like(piece)
            for a, b in spans:
                only[a:b] = piece[a:b]
            self.parts.append((self.engine.write(only[spans[0][0] : spans[-1][1]]), sim))
        else:
            self.parts.append(("", sim))

    def _mine(self, piece: np.ndarray) -> tuple[list[tuple[int, int]], float]:
        """本人の声の範囲と、いちばん高い声の近さ。

        本人と他人の声が続けて入ることがあるので、間で分けて 1 つずつ判定する。
        """
        found, best = [], 0.0
        spans = phrases(piece)
        for a, b in spans:
            sim = self.engine.similarity(piece[a:b])
            best = max(best, sim)
            seconds = voiced_seconds(clearest(piece[a:b]))
            # ほかの人の声に続く、判定できないほど短い声は、その人の続きとみなす
            margin = 0.0 if self.after_other and seconds < TOO_SHORT else np.interp(seconds, *SHORT_MARGIN)
            self.after_other = sim < self.engine.threshold - margin
            if self.after_other and (edge := self._edge(piece[a:b])):
                best = max(best, edge[2])
                found.append((a + edge[0], a + edge[1]))
                self.after_other = edge[1] < b - a
            elif not self.after_other:
                found.append((a, b))
        # まだ本人と確かめられず、短い声ばかりで決め手がないときは、まとめて判定する
        if len(spans) > 1 and max([best, *(s for _, s in self.parts)]) < self.engine.threshold:
            whole = self.engine.similarity(np.concatenate([piece[a:b] for a, b in spans]))
            if whole >= self.engine.threshold:
                found, best, self.after_other = spans, whole, False
        return found, best

    def _edge(self, x: np.ndarray) -> tuple[int, int, float] | None:
        """他人の声と間をあけずに続いた、本人の声の範囲（終わり側、なければ始め側）と、声の近さ。"""
        size, step, limit = int(EDGE_SECONDS * RATE), int(EDGE_STEP * RATE), self.engine.threshold - np.interp(EDGE_SECONDS, *SHORT_MARGIN)
        if len(x) < size + step:
            return None
        for y in (x, x[::-1]):  # 逆向きの y は位置の計算だけに使い、判定には元の向きの音を渡す
            back, end = y is not x, len(x)
            while end >= size:
                part = y[end - size : end]
                if self.engine.similarity(part[::-1] if back else part) < limit:
                    break
                end -= step
            if end == len(x):
                continue
            start = max(0, end + step - size)  # ここまでは本人。前後でいちばん静かな所を境目にする
            a, b = max(0, start - step), min(len(y), start + step)
            v = np.convolve(levels(y[a:b]), np.ones(5), "valid")
            cut = a + (int(v.argmin()) + 2) * 320 if start and len(v) else 0
            span = (0, len(x) - cut) if back else (cut, len(x))
            piece = x[slice(*span)]
            sim = self.engine.similarity(piece)
            if sim >= self.engine.threshold - np.interp(voiced_seconds(clearest(piece)), *SHORT_MARGIN):
                return *span, sim
        return None

    def finish(self, x: np.ndarray) -> Result:
        if len(x) < MIN_SECONDS * RATE:
            return Result("", 0.0, "短すぎる")
        while self.feed(x):
            pass
        self._part(x, len(x))
        if not self.parts:
            return Result("", 0.0, "音が小さすぎる")
        best = max(s for _, s in self.parts)
        if best < self.engine.threshold:
            return Result("", best, "登録した声と違う")
        text = join([t for t, _ in self.parts])
        return Result(text, best, "" if text else "言葉が聞き取れない")


class Engine:
    def __init__(self, models: Path, threads: int = 4, threshold: float = 0.60):
        import onnxruntime
        import sherpa_onnx

        onnxruntime.disable_telemetry_events()  # 環境変数（__init__.py）と合わせて、利用情報の送信を止める
        from ondevice.onnx.run import OnnxTranscriber

        from .words import install

        install()
        self.threshold = threshold
        self.asr = OnnxTranscriber(models / "haas-ja-v1.5-onnx", provider="cpu", threads=threads)
        self.spk = sherpa_onnx.SpeakerEmbeddingExtractor(
            sherpa_onnx.SpeakerEmbeddingExtractorConfig(
                model=str(models / "speaker-onnx" / "3dspeaker_speech_eres2netv2_sv_zh-cn_16k-common.onnx"),
                num_threads=threads,
            )
        )
        self.voice: np.ndarray | None = None  # 判定用（録音ごとのベクトルの平均）
        self.focus: np.ndarray | None = None  # Haas に渡す声の特徴
        self.vocabulary = None

    def _embed(self, x: np.ndarray) -> np.ndarray:
        s = self.spk.create_stream()
        s.accept_waveform(RATE, x)
        s.input_finished()
        v = np.array(self.spk.compute(s), dtype=np.float32)
        return v / np.linalg.norm(v)

    def enroll(self, clips: list[np.ndarray], progress=lambda done, left: None) -> list[float]:
        """録音から声を登録し、録音ごとの「残り全部との近さ」を返す（低いものは録り直しの目安）。

        progress には、進み具合（0〜1）と残りの秒数の見込みを渡す。
        """
        if len(clips) < 2:
            raise ValueError("声の登録には録音が 2 本以上必要です")
        progress(0, 0)
        e = np.stack([self._embed(c) for c in clips])
        if not np.isfinite(e).all():
            raise ValueError("短すぎて声の特徴を取り出せない録音があります")
        rest = [np.mean(np.delete(e, i, 0), 0) for i in range(len(e))]
        self.voice = e.mean(0) / np.linalg.norm(e.mean(0))
        self.focus = self._voiceprint(np.concatenate(clips)[: 20 * RATE], progress)
        progress(1, 0)
        return [float(v @ r / np.linalg.norm(r)) for v, r in zip(e, rest)]

    def _voiceprint(self, x: np.ndarray, progress) -> np.ndarray:
        """Haas に渡す声の特徴。声の長さに比例して数十秒かかるので、最初の 1 秒で速さを測り、進み具合を知らせる。"""
        self.asr.voiceprint(x[:RATE])  # 1 回目は準備の時間が入るので、測るのは 2 回目
        t = time.monotonic()
        self.asr.voiceprint(x[:RATE])
        need = (time.monotonic() - t) * len(x) / RATE
        got, start = [], time.monotonic()
        work = threading.Thread(target=lambda: got.append(self.asr.voiceprint(x)), daemon=True)
        work.start()
        while work.is_alive():
            past = time.monotonic() - start
            progress(min(0.99, past / need), max(0.0, need - past))
            work.join(0.3)
        if not got:
            raise RuntimeError("声の解析に失敗しました")
        return got[0]

    def save(self, path: Path) -> None:
        np.savez(path, voice=self.voice, focus=self.focus)

    def load(self, path: Path) -> None:
        with np.load(path) as d:
            self.voice, self.focus = d["voice"], d["focus"]

    def set_words(self, lines: list[str]) -> None:
        """1 行に「表記=読み,読み」。空行と # で始まる行は無視する。"""
        from ondevice.onnx.boosting import Vocabulary

        lines = [s.strip() for s in lines if s.strip() and not s.strip().startswith("#")]
        self.vocabulary = Vocabulary.parse(lines) if lines else None

    def similarity(self, x: np.ndarray) -> float:
        return float(self.voice @ self._embed(clearest(x)))

    def write(self, x: np.ndarray, words: bool = True) -> str:
        return self.asr.transcribe(x, mode="intended", speaker=self.focus, vocabulary=self.vocabulary if words else None)

    def warm_up(self) -> None:
        """最初の 1 回だけ遅くなるのを避ける。"""
        x = np.random.default_rng(0).normal(0, 0.01, 5 * RATE).astype(np.float32)
        self.similarity(x)
        self.write(x)

    def begin(self) -> Utterance:
        if self.voice is None:
            raise RuntimeError("声が登録されていません")
        return Utterance(self)

    def transcribe(self, x: np.ndarray) -> Result:
        return self.begin().finish(np.ascontiguousarray(x, dtype=np.float32))
