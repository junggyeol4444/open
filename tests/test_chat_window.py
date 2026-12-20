"""채팅 창 서버: 글로 대화, 명령어, 허락 묻기(예/아니오), 토큰 없는 요청 막기."""

import json
import threading
import time
import urllib.request

import pytest

from jarvis.app import Jarvis
from jarvis.ui.server import ChatApp


@pytest.fixture
def app(cfg):
    cfg.parts.watch_user = False
    a = ChatApp(lambda ask, notify: Jarvis(cfg, ask=ask, notify=notify, register_parts=False))
    t = threading.Thread(target=a.serve, kwargs={"open_window": False}, daemon=True)
    t.start()
    time.sleep(0.3)
    yield a
    a.server.shutdown()


def call(a, path, body=None, token=True):
    req = urllib.request.Request(a.url.rstrip("/") + path, method="POST" if body is not None else "GET",
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"X-Jarvis-Token": a.token if token else "x", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def wait_for(a, pred, after=0, timeout=10):
    end = time.time() + timeout
    seen = []
    while time.time() < end:
        evs = call(a, f"/api/events?after={after}")
        seen += evs
        after = max([after] + [e["id"] for e in evs])
        hit = [e for e in seen if pred(e)]
        if hit:
            return hit[0], after
    raise AssertionError(seen)


def test_page_has_token(app):
    html = urllib.request.urlopen(app.url).read().decode("utf-8")
    assert app.token in html and "자비스" in html


def test_rejects_without_token(app):
    with pytest.raises(urllib.error.HTTPError):
        call(app, "/api/status", token=False)


def test_chat_and_commands(app):
    call(app, "/api/send", {"text": "이거 기억해 정결 님은 마크 플러그인을 만든다"})
    ev, n = wait_for(app, lambda e: e["type"] == "reply" and "기억할게요" in e["text"])
    call(app, "/api/send", {"text": "/기억"})
    ev, n = wait_for(app, lambda e: e["type"] == "reply" and "마크 플러그인" in e["text"], after=n)


def test_ask_yes_no_from_window(app):
    result = {}

    def worker():
        result["ok"] = app.j.gate.allow("delete_file", "파일 삭제")

    threading.Thread(target=worker, daemon=True).start()
    ev, n = wait_for(app, lambda e: e["type"] == "ask")
    assert "삭제" in ev["text"]
    call(app, "/api/answer", {"ask_id": ev["ask_id"], "yes": True})
    for _ in range(50):
        if "ok" in result:
            break
        time.sleep(0.05)
    assert result["ok"] is True
