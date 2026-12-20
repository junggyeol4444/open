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


# --- 파일 끌어다 놓기, 글자씩 나오는 대답, 대화 기록 ---------------------------------

from jarvis.core.part import Kind, Needs, Part  # noqa: E402


class StreamLang(Part):
    """같은 규격의 가짜 언어 부품: 대답을 조각으로 흘려 보내고, 받은 파일 내용을 되돌려 준다."""

    kind = Kind.LANGUAGE
    name = "stream-lang"
    needs = Needs(10, 0)

    def __init__(self):
        super().__init__(None)
        self.contexts = []

    def _call(self, mode, text="", context="", stream=None, **kw):
        if mode == "understand":
            return {"intent": "chat", "goal": text, "topic": "", "args": {}, "feedback": 0}
        if mode != "chat":
            return {}
        self.contexts.append(context)
        answer = "파일에 " + ("바나나" if "바나나" in context else "없음") + " 이 있어요"
        if stream is not None:
            for ch in answer:
                stream(ch)
                time.sleep(0.03)
        return answer


def upload(a, name, data: bytes):
    from urllib.parse import quote

    req = urllib.request.Request(a.url.rstrip("/") + "/api/upload", method="POST", data=data,
                                 headers={"X-Jarvis-Token": a.token, "X-File-Name": quote(name),
                                          "Content-Type": "application/octet-stream"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def test_drop_file_and_streamed_answer(app):
    lang = StreamLang()
    app.j.registry.add(lang)
    r = upload(app, "장보기 목록.txt", "사과\n바나나\n우유".encode("utf-8"))
    assert r["path"].endswith("장보기 목록.txt")
    call(app, "/api/send", {"text": "이 파일에 뭐 있어?", "files": [r["path"]]})
    ev, n = wait_for(app, lambda e: e["type"] == "user")
    assert ev["files"] == ["장보기 목록.txt"]  # 받아 둔 이름 앞의 시각·번호는 떼고 보여 줌
    ev, n = wait_for(app, lambda e: e["type"] == "reply" and "파일에" in e["text"], after=0)
    assert "바나나" in ev["text"]
    assert any("바나나" in c for c in lang.contexts)
    deltas = [e for e in call(app, "/api/events?after=0") if e["type"] == "delta"]
    assert len(deltas) >= 2, deltas  # 한 번에 오지 않고 나눠서 옴
    assert "".join(d["text"] for d in deltas) == ev["text"]
    # 파일 글은 자체 모델 학습 재료로도 남는다 (지우지 않음)
    from jarvis.mind.corpus import read

    assert any("바나나" in r["text"] for r in read(app.j.cfg.data_dir, "file"))


def test_send_rejects_files_outside_inbox(app, tmp_path):
    lang = StreamLang()
    app.j.registry.add(lang)
    secret = tmp_path / "secret.txt"
    secret.write_text("바나나 비밀", encoding="utf-8")
    call(app, "/api/send", {"text": "이거 읽어", "files": [str(secret)]})
    ev, n = wait_for(app, lambda e: e["type"] == "reply" and "자비스예요" not in e["text"])
    assert not any("비밀" in c for c in lang.contexts)  # 창이 받아 둔 파일만 읽는다


def test_history_survives_restart(cfg):
    cfg.parts.watch_user = False

    def start():
        a = ChatApp(lambda ask, notify: Jarvis(cfg, ask=ask, notify=notify, register_parts=False))
        threading.Thread(target=a.serve, kwargs={"open_window": False}, daemon=True).start()
        time.sleep(0.3)
        return a

    a = start()
    call(a, "/api/send", {"text": "이거 기억해 기록 시험 문장"})
    wait_for(a, lambda e: e["type"] == "reply" and "자비스예요" not in e["text"])
    a.server.shutdown()
    a.j.close() if hasattr(a.j, "close") else None
    time.sleep(0.2)
    b = start()
    try:
        rows = call(b, "/api/history")
        assert [r["type"] for r in rows] == ["user", "reply"]  # 시작 인사는 기록에 안 남김
        assert rows[-2]["text"] == "이거 기억해 기록 시험 문장"
        assert call(b, f"/api/history?before={rows[0]['t']}") == []  # 더 앞선 기록은 없음
    finally:
        b.server.shutdown()
