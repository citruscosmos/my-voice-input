"""用語の一覧（words.txt）の読み書きと、直した文字から覚える語を見つける処理。

1 行に 1 語。「表記=読み,読み」で登録し、「表記」だけなら、その通りに聞こえた言葉をそのまま書く。
「-表記」は、そこまでに出た同じ表記の用語（最初から入っている用語など）を使わない。
"""
from __future__ import annotations

import difflib
import re

from .words import KEEP

_TOKEN = re.compile(r"[ァ-ヴーA-Za-z0-9]+(?:[.+#_/-][A-Za-z0-9]+)*[+#]*|[一-龥々]+|\s+|.", re.S)
# 教えるときに、言葉のあとに続けて言う文（page.html の PHRASES と同じ）と、その聞こえ方
TAILS = {"": "", "を使います": r"[をお]?(使い|つかい)ます$", "の話です": r"の?(話|はなし)です$"}
KANA = re.compile(r"[ァ-ヴー]+")
_MARKS = " 　\t\r\n、。？！?!"


def key(name: str) -> str:
    """同じ語とみなす形（大文字と小文字、間の空白は区別しない）。"""
    return re.sub(r"\s", "", name).lower()


def _split(line: str) -> tuple[str, list[str]]:
    """表記と読み。認識のコードと同じく、全角の「＝」「，」「、」でも分ける。"""
    name, *rest = re.split(r"[=＝]", line.strip(), maxsplit=1)
    return name.strip(), [r.strip() for r in re.split(r"[,，、]", rest[0] if rest else "") if r.strip()]


def _is_off(line: str) -> bool:
    return line.strip().startswith("-") and not re.search(r"[=＝]", line)


def _entries(text: str) -> list[str]:
    return [s for s in map(str.strip, text.splitlines()) if s and not s.startswith("#")]


def collect(*texts: str) -> dict[str, list[str]]:
    """一覧を合わせた（表記 → 読み）。同じ語の読みは 1 つにまとめ、表記はあとに書いたもの（自分の一覧）にする。"""
    found: dict[str, tuple[str, list[str]]] = {}
    for line in _entries("\n".join(texts)):
        if _is_off(line):
            found.pop(key(line[1:]), None)
            continue
        name, readings = _split(line)
        have = found.get(key(name), (name, []))[1]
        found[key(name)] = name, have + [r for r in dict.fromkeys(readings) if r not in have]
    # それ自体が登録されている言葉は、ほかの用語の読みにしない（「グエン」を登録したら、Qwen に変えない）
    return {n: [r for r in rs if key(r) == k or key(r) not in found] for k, (n, rs) in found.items()}


def merge_words(*texts: str) -> list[str]:
    return [f"{k}={','.join(v)}" if v else k for k, v in collect(*texts).items()]


def _check(name: str, readings: list[str]) -> tuple[str, list[str]]:
    name, readings = " ".join(name.split()), [" ".join(r.split()) for r in readings]
    if not name:
        raise ValueError("正しい表記が空です")
    if re.search(r"[=＝]", name) or name[0] in "#-":
        raise ValueError(f"「{name}」は登録できません（「=」を含む表記と、「#」「-」で始まる表記は使えません）")
    if any(re.search(r"[=＝,，、]", r) for r in readings):
        raise ValueError("読みに「=」と「,」「、」は使えません")
    return name, [r for r in dict.fromkeys(readings) if r and r != name]


def _without(text: str, name: str, off: bool) -> list[str]:
    """name の行（off なら「-name」の行）を除いた、すべての行。"""
    def same(s: str) -> bool:
        s = s.strip()
        if not s or s.startswith("#") or _is_off(s) != off:
            return False
        return key(s[1:] if off else _split(s)[0]) == key(name)

    return [s for s in text.splitlines() if not same(s)]


def _text(lines: list[str]) -> str:
    return "\n".join(lines) + "\n" if lines else ""


def add(text: str, name: str, readings: list[str], builtin: str = "") -> str:
    """用語を足した一覧。すでに自分の行があれば、読みだけを足す。"""
    name, readings = _check(name, readings)
    for other, have in collect(builtin, text).items():
        for r in readings:
            if key(other) != key(name) and key(r) in {key(other), *map(key, have)}:
                raise ValueError(f"「{r}」は、用語「{other}」でも使っています。先に「{other}」を使わないようにしてください")
    lines = _without(text, name, off=True)
    for i, line in enumerate(lines):
        if line.strip() and not line.strip().startswith("#") and key(_split(line)[0]) == key(name):
            have = _split(line)[1]
            have += [r for r in readings if r not in have]
            lines[i] = f"{name}={','.join(have)}" if have else name
            return _text(lines)
    return _text([*lines, f"{name}={','.join(readings)}" if readings else name])


def remove(text: str, name: str) -> str:
    """自分の用語を消した一覧。"""
    return _text(_without(text, name, off=False))


def turn(text: str, name: str, on: bool) -> str:
    """最初から入っている用語を、使う・使わないようにした一覧。"""
    lines = _without(text, name, off=True)
    return _text(lines if on else [f"-{name}", *lines])  # 自分の行より前に書き、自分の用語は残す


def usual(word: str) -> bool:
    """普通に使う言葉かもしれないか。漢字とひらがなだけの言葉と、短いカタカナの言葉。"""
    return len(word) < 3 or not re.search(r"[A-Za-z]|[ァ-ヴー]{4}|[ァ-ヴー][一-龥]|[一-龥][ァ-ヴー]", word)


def caution(word: str, on: bool) -> str:
    """普通に使う言葉かもしれないときの注意。on は、最初からチェックを入れて見せるか。"""
    if on:
        return "普通に使う言葉なら、チェックを外してください" if KANA.fullmatch(word) else ""
    return f"普通に使う言葉かもしれません。覚えると、正しく「{word}」と話したときも変わります"


def cut(text: str, tail: str) -> str:
    """教えるときに言った「〇〇を使います」などから、〇〇だけを取り出す。"""
    text = text.strip(_MARKS)
    return re.sub(TAILS[tail], "", text).strip(_MARKS) if TAILS.get(tail) else text


def changes(before: str, after: str) -> list[tuple[str, str]]:
    """直す前と後の文字から、入れ替わった（間違い、正しい）の組を取り出す。"""
    a, b = _TOKEN.findall(before.strip()), _TOKEN.findall(after.strip())
    found: list[list[int]] = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        if found and not "".join(a[found[-1][1] : i1]).strip():  # 空白だけをはさむ直しは、1 つの語とみなす
            found[-1][1], found[-1][3] = i2, j2
        else:
            found.append([i1, i2, j1, j2])
    pairs = [("".join(a[i1:i2]).strip(_MARKS), "".join(b[j1:j2]).strip(_MARKS)) for i1, i2, j1, j2 in found]
    return [(w, r) for w, r in dict.fromkeys(pairs) if w and r and w != r]


def suggest(before: str, after: str, words: dict[str, list[str]]) -> list[dict]:
    """直した箇所ごとの、覚え方の案。on は、すすめるか。keep は、正しい言葉をそのまま書くように覚える。"""
    out = []
    names = {key(n): n for n in words}
    for wrong, right in changes(before, after):
        keep = key(wrong) in names and key(wrong) != key(right)
        if keep:
            on, note = True, f"「{right}」が「{wrong}」に置き換わらないようにします"
        elif len(wrong) > 20 or len(right) > 40:
            on, note = False, "直した範囲が長いので、言葉だけに縮めてください"
        else:
            # 言葉を足しただけの直し（システム → システムd）は、元の言葉が普通に使う言葉のことが多い
            on = not usual(wrong) and wrong not in KEEP and (key(wrong) == key(right) or key(wrong) not in key(right))
            note = caution(wrong, on)
        out.append({"wrong": wrong, "right": right, "keep": keep, "on": on, "note": note})
    return out


def learn(text: str, item: dict, builtin: str = "") -> str:
    """suggest の案（画面で直したもの）を 1 つ覚えた一覧。"""
    wrong, right = str(item["wrong"]).strip(), str(item["right"]).strip()
    return add(text, right, [] if item.get("keep") or key(wrong) == key(right) else [wrong], builtin)
