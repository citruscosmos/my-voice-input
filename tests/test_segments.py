"""話の途中での区切りと、本人・他人が混ざるときの扱い。モデルは使わない。"""
import numpy as np

from voice_input.engine import RATE, Utterance, clearest, find_cut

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


def talk(sims):
    x = np.concatenate([voice(5), quiet(0.8), voice(5), quiet(0.8), voice(3)])
    e = Fake(sims); u = Utterance(e)
    for t in range(1, len(x) // RATE): u.feed(x[: t * RATE])
    ahead = len(e.seen)
    return u.finish(x), e, ahead, len(x)


def test_every_sample_is_used_once_and_most_is_done_before_release():
    r, e, ahead, n = talk([0.8] * 3)
    assert r.text == "<1><2><3>" and sum(e.seen) == n and ahead == 2


def test_other_person_in_the_middle_is_dropped():
    r, *_ = talk([0.8, 0.2, 0.5])
    assert r.text == "<1><2>" and r.similarity == 0.8


def test_all_other_people_is_rejected():
    r, *_ = talk([0.5, 0.2, 0.3])
    assert r.text == "" and r.reason == "登録した声と違う"


def test_period_in_the_middle_of_a_sentence_is_fixed():
    from voice_input.engine import join
    assert join(["大きな電流が流れ。", "充電器に。", "", "保護が働きます。", "次です。"]) == "大きな電流が流れ、充電器に、保護が働きます。次です。"
    assert join(["電圧が残ります。", "注意で。"]) == "電圧が残ります。注意で。"
