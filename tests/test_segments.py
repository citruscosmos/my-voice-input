"""話の途中での区切りと、本人・他人が混ざるときの扱い。モデルは使わない。"""
import numpy as np
import pytest

from voice_input.engine import RATE, Utterance, clearest, find_cut, voiced_seconds

rng = np.random.default_rng(0)
voice = lambda s: rng.normal(0, 0.1, int(s * RATE)).astype("float32")
quiet = lambda s: rng.normal(0, 0.0005, int(s * RATE)).astype("float32")


def test_cut_is_inside_the_pause_and_not_before_the_minimum():
    x = np.concatenate([voice(2), quiet(0.6), voice(3), quiet(0.6), voice(1)])
    assert 5.6 * RATE <= find_cut(x) <= 6.2 * RATE
    assert find_cut(x[: 4 * RATE]) is None


def test_no_pause_is_cut_only_at_the_limit():
    x = voice(16)
    assert find_cut(x[: 14 * RATE]) is None and find_cut(x) >= 4 * RATE


def test_clearest_picks_the_loud_part():
    x = np.concatenate([quiet(3), voice(4), quiet(3)])
    assert abs(clearest(x)).mean() > 0.07


class Fake:
    threshold = 0.6

    def __init__(self, sims): self.sims, self.seen = iter(sims), []
    def similarity(self, x): return next(self.sims)
    def write(self, x): self.seen.append(len(x)); return f"<{len(self.seen)}>"


@pytest.fixture(autouse=True)
def edge(request, monkeypatch):
    """Fake は判定の結果を順に返すだけなので、まとまりの端を調べ直す処理は止める。Voices の試験では動かす。"""
    if "edge_search" not in request.keywords:
        monkeypatch.setattr(Utterance, "_edge", lambda self, x: None)


def talk(sims):
    x = np.concatenate([voice(5), quiet(0.8), voice(5), quiet(0.8), voice(3)])
    e = Fake(sims); u = Utterance(e)
    for t in range(1, len(x) // RATE): u.feed(x[: t * RATE])
    ahead = len(e.seen)
    return u.finish(x), e, ahead, len(x)


def test_every_sample_is_used_once_and_most_is_done_before_release():
    r, e, ahead, n = talk([0.8] * 3)
    assert r.text == "<1><2><3>" and n - 2 * RATE < sum(e.seen) <= n and ahead == 2  # 間のほかは捨てない


def test_other_person_in_the_middle_is_dropped():
    r, *_ = talk([0.8, 0.2, 0.7])
    assert r.text == "<1><2>" and r.similarity == 0.8


def test_long_part_needs_the_full_threshold_after_the_speaker_is_known():
    r, *_ = talk([0.8, 0.55, 0.8])
    assert r.text == "<1><2>"


def tail(sim, seconds):
    """本人の声、間、短い最後の区切り。最後の区切りの判定に使われた音の長さも返す。"""
    x = np.concatenate([voice(5), quiet(0.8), voice(seconds)])
    e = Fake([0.8, sim]); used = []; get = e.similarity
    e.similarity = lambda p: used.append(len(p) / RATE) or get(p)
    return Utterance(e).finish(x).text, used[-1]


def test_short_tail_is_judged_alone_with_a_margin():
    text, used = tail(0.45, 0.8)
    assert text == "<1><2>" and used < 1.5  # 短い声は本人でも低く出る。直前の本人の声は混ぜない
    assert tail(0.3, 0.8)[0] == "<1>" and tail(0.45, 1.9)[0] == "<1>"


def test_voiced_seconds_ignores_silence():
    assert 0.9 <= voiced_seconds(np.concatenate([quiet(1), voice(1), quiet(1)])) <= 1.1


def test_all_other_people_is_rejected():
    r, *_ = talk([0.5, 0.2, 0.3])
    assert r.text == "" and r.reason == "登録した声と違う"


def test_period_in_the_middle_of_a_sentence_is_fixed():
    from voice_input.engine import join
    assert join(["大きな電流が流れ。", "充電器に。", "", "保護が働きます。", "次です。"]) == "大きな電流が流れ、充電器に、保護が働きます。次です。"
    assert join(["電圧が残ります。", "注意で。"]) == "電圧が残ります。注意で。"


def test_other_voice_right_after_mine_is_removed_from_the_same_part():
    x = np.concatenate([voice(3), quiet(0.6), voice(1)])  # 4 秒たまる前なので、1 つの区切りになる
    e = Fake([0.8, 0.2]); r = Utterance(e).finish(x)
    assert r.text == "<1>" and abs(e.seen[0] - 3 * RATE) < 0.3 * RATE


def test_other_voice_between_mine_is_silenced():
    x = np.concatenate([voice(1.2), quiet(0.5), voice(1), quiet(0.5), voice(1.2)])
    e = Fake([0.8, 0.2, 0.8]); e.write = lambda p: e.seen.append(p) or "x"
    assert Utterance(e).finish(x).text == "x"
    mid = e.seen[0][int(1.95 * RATE) : int(2.45 * RATE)]
    assert not mid.any() and e.seen[0][: RATE].any() and e.seen[0][-RATE:].any()


def test_several_short_phrases_are_judged_together():
    x = np.concatenate([voice(0.6), quiet(0.6), voice(0.6)])
    assert Utterance(Fake([0.5, 0.5, 0.7])).finish(x).text == "<1>"
    assert Utterance(Fake([0.5, 0.5, 0.5])).finish(x).reason == "登録した声と違う"
    e = Fake([0.2, 0.5, 0.7])  # 1 つずつでは決まらなくても、まとめて本人と分かれば全部使う
    assert Utterance(e).finish(x).text == "<1>" and e.seen[0] > 1.5 * RATE


def test_tiny_voice_follows_the_other_person_before_it():
    x = np.concatenate([voice(5), quiet(0.8), voice(3), quiet(0.6), voice(0.3)])
    assert Utterance(Fake([0.8, 0.2, 0.45])).finish(x).text == "<1>"
    x = np.concatenate([voice(5), quiet(0.8), voice(0.3)])  # 自分の声のあとなら残す
    assert Utterance(Fake([0.8, 0.45])).finish(x).text == "<1><2>"


class Voices:
    """0 秒から並ぶ（本人か、秒数）の声。判定に使われた音に、本人がどれだけ入っているかを近さにする。"""

    def __init__(self, *turns):
        self.x = np.concatenate([voice(s) for _, s in turns]); mine = np.concatenate([np.full(int(s * RATE), m) for m, s in turns])
        self.x = np.where(mine, np.abs(self.x), -np.abs(self.x)).astype("float32")  # 本人の音は正、他人の音は負にして見分ける

    threshold = 0.6
    def similarity(self, p): return 0.9 * float((clearest(p) > 0).mean())
    def write(self, p): self.got = p; return "x"


@pytest.mark.edge_search
def test_my_voice_right_after_another_voice_is_kept():
    e = Voices((False, 6), (True, 3)); r = Utterance(e)
    sim = e.similarity; e.similarity = lambda p: 0.1 if len(p) > 8 * RATE else sim(p)  # 全体では他人と判定される
    assert r.finish(e.x).text == "x" and 2.5 * RATE < len(e.got) <= 4 * RATE  # 境目は 1 秒までずれる。自分の声を残す側に寄せている


@pytest.mark.edge_search
def test_my_voice_right_before_another_voice_is_kept():
    e = Voices((True, 3), (False, 6)); sim = e.similarity; e.similarity = lambda p: 0.1 if len(p) > 8 * RATE else sim(p)
    assert Utterance(e).finish(e.x).text == "x" and 2.5 * RATE < len(e.got) <= 4 * RATE  # 境目は 1 秒までずれる。自分の声を残す側に寄せている


@pytest.mark.edge_search
def test_another_voice_alone_is_still_dropped():
    e = Voices((False, 7)); assert Utterance(e).finish(e.x).reason == "登録した声と違う"
