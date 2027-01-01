"""「用語を直す・教える」の画面。この PC の中だけで開くページを、いつものブラウザーに出す。

127.0.0.1 だけで待ち受け、起動ごとに変わる合言葉を持つページの求めにだけ答える。文字も声も、ファイルにも外にも出さない。
"""
from __future__ import annotations

import json
import os
import secrets
import shutil
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import terms
from .engine import RATE, loudness, phrases
from .words import KEEP

HTML = Path(__file__).with_name("page.html")
# ページから外へつなぐことを、ブラウザーにも禁じる
POLICY = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
LISTEN_SECONDS, QUIET_SECONDS = 6, 0.7  # 1 回に聞く長さの上限と、言い終わりとみなす静かさ
TICKET_SECONDS = 60
QUIET_DB = -50  # これより小さい音だけなら、まだ話していない


def said(x) -> bool:
    """言い終わったか。声のあと、QUIET_SECONDS 静かなら終わり。"""
    if len(x) < RATE // 2 or loudness(x) < QUIET_DB:
        return False
    spans = phrases(x)
    return bool(spans) and len(x) - spans[-1][1] > QUIET_SECONDS * RATE


class Page:
    def __init__(self, service, words: Path, builtin: str):
        self.service, self.words, self.builtin = service, words, builtin
        self.token = secrets.token_urlsafe(24)
        self.tickets: dict[str, float] = {}  # 合言葉と 1 回だけ引き換える券と、その期限
        self.server: ThreadingHTTPServer | None = None
        self.editing, self.listening = threading.Lock(), threading.Event()

    def url(self) -> str:
        """ページの場所。まだ待ち受けていなければ始める。"""
        if not self.server:
            self.server = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
            self.server.daemon_threads = True
            threading.Thread(target=self.server.serve_forever, daemon=True).start()
        # 開く場所は、ブラウザーの起動の引数として、同じ PC のほかの利用者にも見える。合言葉そのものは載せない
        ticket = secrets.token_urlsafe(24)
        self.tickets[ticket] = time.monotonic() + TICKET_SECONDS
        return f"http://127.0.0.1:{self.server.server_port}/#{ticket}"

    def enter(self, ticket: str) -> dict:
        end = self.tickets.pop(ticket, 0)
        return {"token": self.token} if time.monotonic() < end else {}

    def read(self) -> str:
        return self.words.read_text(encoding="utf-8-sig") if self.words.exists() else ""

    def _write(self, text: str) -> None:
        path = Path(os.path.realpath(self.words))  # ほかの場所へのリンクなら、リンク先を書き換える
        if path.exists() and not os.access(path, os.W_OK):
            raise ValueError("words.txt が読み取り専用なので、登録できません")
        new = path.with_name(path.name + ".new")  # 途中で止まっても、今の一覧を壊さない
        new.write_text(text, encoding="utf-8")
        if path.exists():
            shutil.copymode(path, new)
        os.replace(new, path)

    def state(self) -> dict:
        text = self.read()
        own, used = terms.collect(text), {terms.key(n) for n in terms.collect(self.builtin, text)}
        return {
            "recent": list(reversed(self.service.recent)),
            "own": [{"name": n, "readings": r} for n, r in own.items()],
            "builtin": [{"name": n, "readings": r, "on": terms.key(n) in used} for n, r in terms.collect(self.builtin).items()],
        }

    def act(self, ask: dict) -> dict:
        """ページからの求め 1 つに答える。断る理由は ValueError で返す。"""
        do = ask.get("do")
        if do == "state":
            return self.state()
        if do == "suggest":
            words = terms.collect(self.builtin, self.read())
            return {"items": terms.suggest(str(ask["before"]), str(ask["after"]), words)}
        if do == "ready":  # 音が届き始めるまで待つ（ここから話してよい）
            return {"ready": self.listening.wait(6)}
        if do == "hear":
            try:
                text = terms.cut(self.service.hear(said, LISTEN_SECONDS, self.listening.set), str(ask.get("tail", "")))
            finally:
                self.listening.clear()
            on = not terms.usual(text) and text not in KEEP
            return {"text": text, "on": on, "note": terms.caution(text, on)}
        with self.editing:
            text = self.read()
            if do == "learn":
                for item in ask["items"]:
                    text = terms.learn(text, item, self.builtin)
            elif do == "teach":
                text = terms.add(text, str(ask["name"]), [str(r) for r in ask["readings"]], self.builtin)
            elif do == "remove":
                text = terms.remove(text, str(ask["name"]))
            elif do == "turn":
                name = str(ask["name"])
                if not ask["on"] and any(terms.key(n) == terms.key(name) for n in terms.collect(text)):
                    raise ValueError(f"「{name}」は、自分でも登録しています。先に「登録した用語」から消してください")
                text = terms.turn(text, name, bool(ask["on"]))
            else:
                raise ValueError("知らない操作です")
            self._write(text)
        return self.state()

    def _handler(page):
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):  # 画面のない実行ファイルでは、表示の先がない
                pass

            def _mine(self) -> bool:
                """ほかのサイトが、名前を偽ってこのページにつなぐのを防ぐ。"""
                return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

            def _send(self, status: int, kind: str, body: bytes) -> None:
                self.send_response(status)
                for k, v in (("Content-Type", f"{kind}; charset=utf-8"), ("Content-Length", str(len(body))), ("Cache-Control", "no-store"),
                             ("Content-Security-Policy", POLICY), ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer")):
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if self.path == "/" and self._mine():
                    self._send(200, "text/html", HTML.read_bytes())
                else:
                    self._send(404, "text/plain", b"")

            def do_POST(self):
                size = int(self.headers.get("Content-Length") or 0)
                token = self.headers.get("X-Token") or ""
                if self._mine() and self.path == "/enter":  # 券は 1 回で使えなくなる
                    got = page.enter(token)
                    return self._send(200 if got else 403, "application/json", json.dumps(got).encode())
                if not self._mine() or not secrets.compare_digest(token.encode(), page.token.encode()) or not 0 < size < 100_000:
                    self.close_connection = True
                    return self._send(403, "application/json", b"{}")
                try:
                    status, answer = 200, page.act(json.loads(self.rfile.read(size)))
                except ValueError as e:
                    status, answer = 400, {"error": str(e)}
                except Exception as e:
                    status, answer = 500, {"error": f"失敗しました: {type(e).__name__}: {e}"}
                self._send(status, "application/json", json.dumps(answer, ensure_ascii=False).encode())

        return Handler


def listen(recorder, done, seconds: float):
    """done(音) になるか seconds たつまで録音する。"""
    rec = recorder.start()
    try:
        if not rec.ready.wait(5) or rec.error:
            raise ValueError(rec.error or "マイクから音が届いていません")
        end = time.monotonic() + seconds
        while time.monotonic() < end and not done(rec.audio()):
            time.sleep(0.05)
    finally:
        recorder.close()
    return rec.audio()
