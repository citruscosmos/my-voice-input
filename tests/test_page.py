import json
import threading
import urllib.error
import urllib.request
from types import SimpleNamespace as K

import numpy as np
import pytest

from voice_input import app, page


class Ear:
    recent = ["ブランジのキーを押します。"]
    def hear(self, done, seconds, on_ready): on_ready(); return "ブランジを使います。"


@pytest.fixture
def site(tmp_path):
    p = page.Page(Ear(), tmp_path / "words.txt", app.BUILTIN_WORDS)
    yield p
    if p.server: p.server.shutdown(); p.server.server_close()


def call(p, body, token=None, host=None):
    address, _, secret = p.url().partition("#")
    headers = {"X-Token": secret if token is None else token} | ({"Host": host} if host else {})
    r = urllib.request.Request(address + "api", json.dumps(body).encode(), headers)
    try:
        with urllib.request.urlopen(r, timeout=10) as f: return f.status, json.load(f)
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read())


def test_correcting_and_teaching_change_the_list(site):
    _, s = call(site, {"do": "suggest", "before": Ear.recent[0], "after": "Ulanziのキーを押します。"})
    assert [(i["wrong"], i["right"], i["on"]) for i in s["items"]] == [("ブランジ", "Ulanzi", True)]
    assert call(site, {"do": "learn", "items": s["items"]})[1]["own"] == [{"name": "Ulanzi", "readings": ["ブランジ"]}]
    assert call(site, {"do": "hear", "tail": "を使います"})[1] == {"text": "ブランジ", "usual": False}
    call(site, {"do": "teach", "name": "Ulanzi", "readings": ["ウランジ"]})
    assert site.words.read_text(encoding="utf-8") == "Ulanzi=ブランジ,ウランジ\n"
    _, s = call(site, {"do": "turn", "name": "ONNX", "on": False})
    assert [w["name"] for w in s["builtin"] if not w["on"]] == ["ONNX"]
    call(site, {"do": "turn", "name": "ONNX", "on": True})
    assert call(site, {"do": "remove", "name": "Ulanzi"})[1]["own"] == [] and site.read() == ""


def test_refusals_are_explained_and_change_nothing(site):
    site.words.write_text("A=あ\n", encoding="utf-8-sig")
    status, a = call(site, {"do": "teach", "name": "B", "readings": ["あ"]})
    assert status == 400 and "「A」" in a["error"] and site.read() == "A=あ\n"


def test_other_sites_and_programs_are_refused(site):
    assert call(site, {"do": "state"}, token="違う".encode().decode("latin-1"))[0] == 403
    assert call(site, {"do": "state"}, token="")[0] == 403
    assert call(site, {"do": "state"}, host="evil.example")[0] == 403
    assert site.server.server_address[0] == "127.0.0.1"
    with urllib.request.urlopen(site.url().partition("#")[0]) as f:
        html = f.read().decode(); assert "default-src 'none'" in f.headers["Content-Security-Policy"]
    assert site.token not in html and Ear.recent[0] not in html  # ページそのものには、合言葉も話した文字もない
    for word in ("http://", "https://", "innerHTML"): assert word not in html


def test_listening_ends_after_the_voice():
    t = np.arange(app.RATE) / app.RATE
    voice, quiet = (0.2 * np.sin(2 * np.pi * 200 * t)).astype("float32"), np.zeros(app.RATE, "float32")
    assert not page.said(quiet) and not page.said(np.r_[quiet, voice]) and page.said(np.r_[quiet, voice, quiet])
    rec = K(ready=threading.Event(), error="", audio=lambda: np.r_[voice, quiet]); rec.ready.set(); log = []
    assert len(page.listen(K(start=lambda: rec, close=lambda: log.append("閉じた")), page.said, 5)) == 2 * app.RATE and log
    rec.error = "マイクを開けません"
    with pytest.raises(ValueError, match="マイク"): page.listen(K(start=lambda: rec, close=lambda: None), page.said, 5)


def test_teaching_waits_while_dictating():
    s = object.__new__(app.Service); s.trigger, s.using = K(recording=True), threading.Lock()
    with pytest.raises(ValueError, match="途中"): s.hear(page.said, 1, lambda: None)
