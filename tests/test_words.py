from voice_input.words import restore


class V:
    def __init__(self, *w): self.w = w
    def find(self, t): return [(t.index(w), t.index(w) + len(w), w) for w in self.w if w in t]


F = V("マイクロファラド")


def test_other_katakana_words_are_kept():
    for plain, boosted in [
        ("マイクロフォンの確認ができる。", "マイクロファラドの確認ができる。"),
        ("マイクロフォンの音量を上げて。", "マイクロファラドを上げて。"),
        ("マイクロソフトのサイトを開いて。", "マイクロファラドのサイトを開いて。"),
        ("どのマイクの入力も拾う。", "どのマイクロファラドも拾う。"),
    ]:
        assert restore(plain, boosted, F) == plain


def test_misheard_terms_are_still_fixed():
    for plain, boosted, w in [
        ("10マイクロファルトのコンデンサ", "10マイクロファラドのコンデンサ", "マイクロファラド"),
        ("ハニングフェイスから取得", "ハギングフェイスから取得", "ハギングフェイス"),
        ("キッドハブに出す", "ギットハブに出す", "ギットハブ"),
        ("いいです2ネットで計算", "イーレスツーネットで計算", "イーレスツーネット"),
        ("馬車照合のしきい値", "話者照合のしきい値", "話者照合"),
        ("鬼キスランタイムを使う", "オニキスランタイムを使う", "オニキスランタイム"),
    ]:
        assert restore(plain, boosted, V(w)) == boosted


def test_one_wrong_and_one_right_in_a_sentence():
    plain, boosted = "マイクロソフトとハニングフェイスを比べる", "マイクロファラドとハギングフェイスを比べる"
    assert restore(plain, boosted, V("マイクロファラド", "ハギングフェイス")) == "マイクロソフトとハギングフェイスを比べる"


def test_common_words_one_letter_apart_are_kept():
    assert restore("ウィンドウを閉じて", "ウィンドウズを閉じて", V("ウィンドウズ")) == "ウィンドウを閉じて"
    assert restore("コーデックの設定", "コーデックス設定", V("コーデックス")) == "コーデックの設定"
    assert restore("ウィンドウズを使う", "ウィンドウズを使う", V("ウィンドウズ")) == "ウィンドウズを使う"
