"""登録した用語に引っ張られて、別の言葉を置き換えてしまうのを防ぐ。

認識は「用語なし」と「用語あり」の 2 通りを出す。用語なしで、はっきり別のカタカナ語
（マイクロソフトなど）に聞こえている箇所は、似た用語（マイクロファラドなど）に置き換えない。
"""
from __future__ import annotations

import difflib
import re
import unicodedata

_KATAKANA = re.compile(r"[ァ-ヴー]{3,}")
SAME = 0.25  # 文字の違いがこの割合までなら、同じ言葉の聞き間違いとみなす


# 用語と 1 文字ほどしか違わない、普通に使う言葉。この通りに聞こえたら置き換えない
KEEP = {"ウィンドウ", "コーデック", "マイクロフォン", "マイクロホン", "ドック", "リポート"}
_SMALL = str.maketrans("ァィゥェォッャュョヮ", "アイウエオツヤユヨワ")
_PARTICLE = re.compile(r"[のをがはにでもとへや]")


def _sound(text: str) -> str:
    """聞き間違えやすい違い（濁点、小さい字、ひらがなとカタカナ）をそろえる。"""
    kana = "".join(chr(ord(c) + 0x60) if "ぁ" <= c <= "ゖ" else c for c in text)
    return "".join(c for c in unicodedata.normalize("NFD", kana) if c not in "\u3099\u309a").translate(_SMALL)


def distance(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[-1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def _another_word(word: str, after: str, term: str) -> bool:
    """用語なしで聞こえた word が、用語 term とは別の言葉か。after は、置き換えられる範囲で word に続く文字。"""
    if word in KEEP and word != term:
        return True
    a, b = _sound(word), _sound(term)
    if distance(a, b) <= SAME * max(len(a), len(b)):
        return False
    if len(a) < len(b) and not _PARTICLE.match(after):  # 長い用語の一部だけがカタカナで聞こえた
        part = min(distance(a, b[i : i + len(a)]) for i in range(len(b) - len(a) + 1))
        return part > SAME * len(a)
    return True


def _plain_span(ops, start: int, end: int) -> tuple[int, int]:
    """用語ありの文字の範囲に当たる、用語なしの文字の範囲。"""
    lo = hi = None
    for tag, i1, i2, j1, j2 in ops:
        if j1 < end and j2 > start:  # 重なる
            equal = tag == "equal"
            a = i1 + max(start - j1, 0) if equal else i1
            b = i2 - max(j2 - end, 0) if equal else i2
            lo, hi = a if lo is None else lo, b
        elif tag == "delete" and start < j1 <= end and lo is not None:
            hi = i2
    return (0, 0) if lo is None else (lo, hi)


def restore(plain: str, boosted: str, vocabulary) -> str:
    """用語ありの文字のうち、別のカタカナ語を置き換えた箇所を、用語なしの文字に戻す。"""
    ops = difflib.SequenceMatcher(None, plain, boosted, autojunk=False).get_opcodes()
    out = boosted
    for start, end, _ in sorted(vocabulary.find(boosted), reverse=True):
        lo, hi = _plain_span(ops, start, end)
        if plain[lo:hi] == boosted[start:end]:
            continue
        for m in _KATAKANA.finditer(plain):
            if m.start() < hi and m.end() > lo and _another_word(m.group(), plain[m.end() : hi], boosted[start:end]):
                lo2, hi2 = min(lo, m.start()), max(hi, m.end())
                # 語の前後が食い違わないよう、広げた分だけ用語あり側も広げる
                out = out[: max(0, start - (lo - lo2))] + plain[lo2:hi2] + out[end + (hi2 - hi) :]
                break
    return out


def install() -> None:
    """認識コードの「用語を採用するか」の判断の前に、上の処理を入れる。"""
    from ondevice.onnx import run

    original = getattr(run.choose, "original", run.choose)

    def choose(plain, boosted, vocabulary, speech):
        return original(plain, restore(plain, boosted, vocabulary), vocabulary, speech)

    choose.original = original
    run.choose = choose
