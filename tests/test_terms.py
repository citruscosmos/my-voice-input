import pytest

from voice_input import terms
from voice_input.app import BUILTIN_WORDS


def test_builtin_term_can_be_turned_off_and_on():
    off = terms.turn("# メモ\nA=あ\n", "ONNX", False)
    assert "ONNX" in terms.collect(BUILTIN_WORDS) and "ONNX" not in terms.collect(BUILTIN_WORDS, off)
    assert "ONNX Runtime" in terms.collect(BUILTIN_WORDS, off)
    assert terms.turn(off, "ONNX", True) == "# メモ\nA=あ\n"
    # 最初から入っている読みをやめて、自分の読みだけにもできる
    assert terms.collect("X=え\n", terms.turn("X=お\n", "X", False))["X"] == ["お"]


def test_word_registered_by_itself_is_not_a_reading_of_another_term():
    assert terms.collect("Qwen=クウェン,グエン", "グエン") == {"Qwen": ["クウェン"], "グエン": []}


def test_adding_keeps_other_lines_and_joins_readings():
    text = "# メモ\nA=あ\n\nKubernetes=クバネティス\n"
    text = terms.add(text, "kubernetes", ["クバネキス", "クバネティス"])
    assert text == "# メモ\nA=あ\n\nkubernetes=クバネティス,クバネキス\n"  # 表記は、あとから書いたものにする
    assert terms.add("-A\n", "A", ["い"]) == "A=い\n"
    assert terms.remove(text, "KUBERNETES") == "# メモ\nA=あ\n\n"


@pytest.mark.parametrize("name, readings", [("", []), ("a=b", []), ("#a", []), ("-a", []), ("a", ["い,う"]), ("a", ["ギットハブ"]), ("a", ["github"])])
def test_lines_that_would_break_the_list_are_refused(name, readings):
    with pytest.raises(ValueError):
        terms.add("", name, readings, BUILTIN_WORDS)


def test_line_breaks_do_not_make_a_new_line():
    assert terms.add("", "A\n-GitHub", ["あ\nB"]) == "A -GitHub=あ B\n"


@pytest.mark.parametrize("before, after, pairs", [
    ("ブランジのキーを押します。", "Ulanziのキーを押します。", [("ブランジ", "Ulanzi")]),
    ("根はグラフ穴で確かめています。", "値はGrafanaで確かめています。", [("根", "値"), ("グラフ穴", "Grafana")]),
    ("クロード codeを使います", "Claude Codeを使います", [("クロード code", "Claude Code")]),
    ("おらまで動かす。", "Ollamaで動かす。", [("おらま", "Ollama")]),
    ("es2ネットv2で調べます", "ERes2NetV2で調べます", [("es2ネットv2", "ERes2NetV2")]),
    ("今日は晴れ", "今日は、晴れ。", []),
    ("同じ", "同じ", []),
])
def test_corrected_words_are_found(before, after, pairs):
    assert terms.changes(before, after) == pairs


def test_usual_words_are_not_learned_by_default():
    s = lambda a, b: [(x["on"], x["keep"]) for x in terms.suggest(a, b, terms.collect(BUILTIN_WORDS))]
    assert s("詐欺を進めて", "作業を進めて") == [(False, False)]
    assert s("善に書く", "Zennに書く") == [(False, False)] and s("トイレで作る", "Tauriで作る") == [(False, False)]
    assert s("システムの状況", "システムdの状況") == [(False, False)] and s("コーデックを選ぶ", "Codexを選ぶ") == [(False, False)]
    assert terms.suggest("モーションを開く", "Notionを開く", {})[0]["note"]  # すすめるときも、普通の言葉かもしれなければ注意を出す
    assert s("ファストapiで書く", "FastAPIで書く") == [(True, False)]
    assert s("Qwenさんに連絡", "グエンさんに連絡") == [(True, True)]


def test_learning_a_correction():
    item = terms.suggest("Qwenさんに連絡", "グエンさんに連絡", terms.collect(BUILTIN_WORDS))[0]
    words = terms.collect(BUILTIN_WORDS, terms.learn("", item, BUILTIN_WORDS))
    assert "グエン" in words and "グエン" not in words["Qwen"]
    assert terms.learn("", {"wrong": "github", "right": "Github"}) == "Github\n"


def test_full_width_marks_and_letter_case_mean_the_same_term():
    text = "Kubernetes＝クバネティス、クーベ\n-v＝ブイ\n"
    assert terms.collect(text) == {"Kubernetes": ["クバネティス", "クーベ"], "-v": ["ブイ"]}
    assert terms.add(text, "Kubernetes", ["クバネキス"]).startswith("Kubernetes=クバネティス,クーベ,クバネキス\n")
    assert terms.collect("GitHub=ギットハブ", "github=ギフハブ") == {"github": ["ギットハブ", "ギフハブ"]}
