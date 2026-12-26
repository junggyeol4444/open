"""윈도우 + Ollama(언어 부품)까지 붙인 실제 확인. CI 에서 Ollama 를 띄우고 qwen3:0.6b 로 돌린다.
JARVIS_OLLAMA_TEST=1 일 때만 돈다."""

import os
import sys
import time

import pytest

from jarvis.config import Config

pytestmark = pytest.mark.skipif(
    os.environ.get("JARVIS_OLLAMA_TEST") != "1", reason="Ollama 확인은 CI 에서만 (JARVIS_OLLAMA_TEST=1)"
)


@pytest.fixture
def jcfg(tmp_path):
    c = Config(home=tmp_path / "home")
    c.parts.language_model = os.environ.get("JARVIS_LANGUAGE_MODEL", c.parts.language_model)
    print("언어 모델:", c.parts.language_model)
    return c


def test_language_part_understands(jcfg):
    from jarvis.parts.language import INTENTS, OllamaLanguage

    lang = OllamaLanguage(jcfg)
    assert lang.available()
    u = lang.call(mode="understand", text="오늘 서울 날씨 검색해줘")
    assert u["intent"] in INTENTS
    print("이해 결과:", u)


def test_chat_answers_with_memory(jcfg):
    from jarvis.app import Jarvis

    j = Jarvis(jcfg)
    j.handle("이거 기억해 내 그래픽카드는 3080 Ti")
    reply = j.handle("안녕, 너는 누구야?")
    print("대화:", reply)
    assert reply and "꺼져 있어요" not in reply
    j.close()


def test_write_code_end_to_end(jcfg):
    from jarvis.app import Jarvis

    j = Jarvis(jcfg)
    out = j.handle("1부터 10까지 더한 값을 출력하는 파이썬 코드 짜줘")
    print("코드 쓰기:", out)
    ep = j.memory.get(j.thinker.last_action_episode)
    assert ep.action == "write_code"
    assert "55" in out, out
    j.close()


@pytest.mark.skipif(sys.platform != "win32", reason="윈도우 전용")
def test_agent_decides_on_notepad(jcfg):
    pytest.importorskip("pywinauto")
    from pywinauto import Application

    from jarvis.app import Jarvis

    app = Application(backend="uia").start("notepad.exe")
    try:
        time.sleep(2)
        app.top_window().set_focus()
        j = Jarvis(jcfg)
        view, elements = j.thinker.agent.observe()
        assert elements, view
        from jarvis.core.part import Kind

        d = j.registry.get(Kind.LANGUAGE).call(mode="decide", text="메모장에 hello 라고 입력해", context=view)
        print("다음 걸음:", d)
        # 화면 조작 부품(jarvis/mind/agent.py)이 실제로 하는 걸음 이름 전부 ('type_into' 가 빠져 있어서 맞는 답도 실패로 봤음)
        assert d.get("do") in {"click", "double_click", "click_target", "type", "type_into", "key", "hotkey", "scroll", "open", "open_app", "open_url",
                               "back", "wait", "done", "fail"}
        u = j.guard.measure()
        print(f"측정: 자비스+Ollama 램 {u.ram_mb:.0f}MB")
        j.close()
    finally:
        app.kill()


def test_embedding_finds_memory_by_meaning(jcfg):
    """qwen3-embedding:0.6b 로 단어가 안 겹치는 기억을 뜻으로 찾는다."""
    from jarvis.app import Jarvis

    j = Jarvis(jcfg)
    assert j._embed(["시험"]) is not None, "임베딩 부품을 못 씀"
    j.memory.remember_fact("정결 님이 키우는 고양이 이름은 나비")
    j.memory.remember_fact("정결 님 그래픽카드는 3080 Ti")
    j.memory.remember_fact("정결 님은 마인크래프트 플러그인을 만든다")
    hits = j.memory.facts("반려묘 이름이 뭐였지?", k=1)
    print("뜻으로 찾기:", hits)
    assert hits == ["정결 님이 키우는 고양이 이름은 나비"]
    j.close()


_PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>자비스 시험 가게</title></head><body>
<h1>자비스 시험 가게</h1>
<input id="q" placeholder="상품 검색">
<button onclick="document.getElementById('out').innerText='검색 결과: '+document.getElementById('q').value+' 재고 7개'">검색</button>
<p id="out"></p></body></html>"""


def test_browser_agent_with_ollama(jcfg):
    pytest.importorskip("playwright")
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    from jarvis.app import Jarvis

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            b = _PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(b)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    jcfg.parts.browser_headless = True
    j = Jarvis(jcfg, ask=lambda q: True)
    try:
        r = j.thinker.browser_agent.run("상품 검색 칸에 키보드를 입력하고 검색 버튼을 눌러서 재고가 몇 개인지 알려줘",
                                        f"http://127.0.0.1:{srv.server_address[1]}/")
        print("브라우저 결과:", r.ok, r.reason, r.steps)
        assert r.ok and "7" in r.reason
    finally:
        j.close()
        srv.shutdown()


def test_project_coder_with_ollama(jcfg, tmp_path):
    from jarvis.app import Jarvis

    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "calc.py").write_text("def add(a, b):\n    return a - b\n", encoding="utf-8")
    (proj / "test_calc.py").write_text("from calc import add\nassert add(2, 3) == 5\nprint('ok')\n", encoding="utf-8")
    j = Jarvis(jcfg, ask=lambda q: True)
    try:
        out = j.handle(f"{proj} 프로젝트에서 add 함수가 빼기를 하고 있어. 더하기로 고쳐줘. 확인 명령은 python test_calc.py")
        print("프로젝트 코딩:", out)
        assert "a + b" in (proj / "calc.py").read_text(encoding="utf-8")
    finally:
        j.close()


@pytest.mark.skipif(sys.platform != "win32" or "1.7b" not in os.environ.get("JARVIS_LANGUAGE_MODEL", ""),
                    reason="윈도우 + 1.7B 작업에서만 (qwen3-vl:2b 를 받음)")
def test_vision_locates_on_screen(jcfg):
    """번호 붙은 요소가 없을 때 쓰는 화면 위치 찾기: 메모장의 '파일' 메뉴 위치를 화면 사진만 보고 찾는다."""
    pytest.importorskip("pywinauto")
    from pywinauto import Application

    from jarvis.parts.screen import OllamaVision, ScreenWatcher

    app = Application(backend="uia").start("notepad.exe")
    try:
        time.sleep(2)
        win = app.top_window()
        win.set_focus()
        win.maximize()
        time.sleep(1)
        items = [c for c in win.descendants(control_type="MenuItem") if c.window_text() in ("File", "파일", "파일(F)")]
        assert items, [c.window_text() for c in win.descendants(control_type="MenuItem")]
        r = items[0].rectangle()
        w = ScreenWatcher(jcfg)
        w.start()
        rgb, offset = w.grab_full()
        png = w.call(force=True)
        v = OllamaVision(jcfg)
        pt = v.locate(png, "the File menu at the top-left of the Notepad window", (rgb.shape[1], rgb.shape[0]), offset)
        print("찾은 위치:", pt, "파일 메뉴:", (r.left, r.top, r.right, r.bottom))
        assert pt is not None
        assert r.left - 30 <= pt[0] <= r.right + 30 and r.top - 30 <= pt[1] <= r.bottom + 30
    finally:
        app.kill()


def test_learns_from_real_web(jcfg):
    """실제 인터넷에서 검색하고 읽고, Qwen3 로 사실을 뽑아 기억하고, 본문·선생 답을 배움 재료로 남긴다."""
    pytest.importorskip("ddgs")
    from jarvis.app import Jarvis
    from jarvis.mind.corpus import read

    j = Jarvis(jcfg)
    try:
        rep = j.learner.learn("아이언맨", pages=2)
        print("웹 학습:", rep.summary(), rep.pages)
        assert rep.pages, "읽은 페이지가 없음"
        assert rep.facts, "뽑은 사실이 없음"
        assert list(read(jcfg.data_dir, "web"))
        assert any(r.get("mode") == "json" for r in read(jcfg.data_dir, "teacher"))
        print("기억:", j.memory.facts("아이언맨", k=3))
    finally:
        j.close()


def test_selflm_learns_from_real_teacher_answers(jcfg):
    """실제 Qwen3 선생 답을 쌓고, 자체 모델을 처음부터 잠깐(CPU 3분) 학습해서 시험 손실이 주는지."""
    pytest.importorskip("torch")
    from jarvis.app import Jarvis
    from jarvis.mind.corpus import read

    jcfg.selflm.min_examples = 20
    jcfg.selflm.sleep_minutes = 3
    jcfg.selflm.use_gpu = False
    j = Jarvis(jcfg)
    try:
        lang = j.registry.get(__import__("jarvis.core.part", fromlist=["Kind"]).Kind.LANGUAGE)
        words = ["날씨 검색해줘", "메모장 열어줘", "음악 틀어줘", "1부터 10까지 더해줘", "오늘 일정 알려줘",
                 "스크린샷 찍어줘", "파이썬 공부해", "계산기 켜줘", "유튜브 열어줘", "안녕"]
        for i in range(40):
            lang.call(mode="understand", text=f"{words[i % len(words)]} ({i})")
        n = sum(1 for _ in read(jcfg.data_dir, "teacher"))
        print("선생 답 기록 수:", n)
        rec = j.train_selflm()
        print("자체 모델 학습:", rec)
        print(j.selflm_report())
        assert rec["val_after"] < rec["val_before"]
    finally:
        j.close()


def test_chat_window_streams_and_reads_dropped_file(jcfg):
    """실제 Qwen3 로 채팅 창 대답이 조각으로 오는지, 끌어다 놓은 파일을 읽고 답하는지."""
    import json
    import threading
    import urllib.request
    from urllib.parse import quote

    from jarvis.app import Jarvis
    from jarvis.ui.server import ChatApp

    jcfg.parts.watch_user = False
    a = ChatApp(lambda ask, notify: Jarvis(jcfg, ask=ask, notify=notify))
    threading.Thread(target=a.serve, kwargs={"open_window": False}, daemon=True).start()
    time.sleep(0.5)

    def req(path, body=None, raw=None, headers=None):
        h = {"X-Jarvis-Token": a.token, "Content-Type": "application/json", **(headers or {})}
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        r = urllib.request.Request(a.url.rstrip("/") + path, data=data, headers=h, method="POST" if data else "GET")
        with urllib.request.urlopen(r, timeout=60) as f:
            return json.loads(f.read().decode())

    try:
        up = req("/api/upload", raw="회의 장소: 3층 보라 회의실\n시간: 오후 4시".encode("utf-8"),
                 headers={"X-File-Name": quote("회의.txt"), "Content-Type": "application/octet-stream"})
        req("/api/send", {"text": "이 파일에서 회의 시간이 몇 시야? 짧게 답해", "files": [up["path"]]})
        end, seen, after = time.time() + 300, [], 0
        while time.time() < end:
            evs = req(f"/api/events?after={after}")
            seen += evs
            after = max([after] + [e["id"] for e in evs])
            if any(e["type"] == "reply" and "자비스예요" not in e["text"] for e in seen):
                break
        reply = [e for e in seen if e["type"] == "reply" and "자비스예요" not in e["text"]][-1]["text"]
        deltas = [e for e in seen if e["type"] == "delta"]
        print("파일 대답:", reply, "/ 조각 수:", len(deltas))
        assert "4" in reply or "네 시" in reply, reply
        assert len(deltas) >= 2  # 글자씩(조각으로) 옴
    finally:
        a.server.shutdown()
        a.j.close()


def test_mail_draft_with_qwen_asks_before_sending(jcfg):
    """실제 Qwen3 가 메일 초안을 쓰고, 보내기 전에 받는 사람·제목·본문을 보여 주며 묻는지 (가짜 메일 서버)."""
    from jarvis.app import Jarvis
    from jarvis.connect.accounts import Accounts
    from jarvis.connect.secrets import SecretStore
    from jarvis.parts.mail import MailHub
    from tests.test_connect import FakeIMAP, FakeSMTP, _mail

    FakeIMAP.boxes = {"imap.naver.com": [_mail(1, "김팀장 <boss@corp.com>", "내일 회의", "내일 10시 회의에 올 수 있나요?")]}
    FakeSMTP.sent = []
    st = SecretStore(jcfg.data_dir, use_keyring=False)
    acc = Accounts(jcfg.data_dir).add("mail", {"provider": "naver", "address": "me@naver.com"})
    st.set(f"mail:{acc['id']}", "앱비번")
    asked = []
    j = Jarvis(jcfg, ask=lambda q: (asked.append(q), True)[1])
    from jarvis.core.part import Kind

    hub = j.registry.get(Kind.MAIL)  # 기본으로 들어간 메일 부품이 가짜 서버를 쓰게
    assert isinstance(hub, MailHub)
    hub.store, hub.imap_factory, hub.smtp_factory = st, FakeIMAP, FakeSMTP
    print(j.handle("새 메일 있어?"))
    out = j.handle("1번 메일에 답장해 줘. 내일 10시 회의 참석하겠다고")
    print("답장:", out, "\n물어본 글:", asked[-1] if asked else None)
    assert asked and "boss@corp.com" in asked[-1]
    assert len(FakeSMTP.sent) == 1 and FakeSMTP.sent[0]["To"] == "boss@corp.com"
    body = FakeSMTP.sent[0].get_content()
    print("보낸 본문:", body)
    assert len(body.strip()) > 5
    assert "정결 님" not in body and "정결님" not in body  # 쓰는 사람 자신을 받는 사람처럼 부르지 않음
    j.close()


def test_initiative_thinks_with_real_qwen(jcfg):
    """스스로 생각하고 먼저 말하기: 진짜 Qwen3 가 상황(일정·기억)을 보고 근거 번호가 붙은 생각을 내는지.
    무엇을 말할지는 모델이 정하므로, 나온 말을 그대로 출력해서 사람이 본다."""
    from datetime import datetime, timedelta

    from jarvis.app import Jarvis
    from jarvis.core.part import Kind, Needs, Part

    class Cal(Part):
        kind = Kind.CALENDAR
        name = "test-calendar"
        needs = Needs(1, 0)

        def _call(self, op="events", **kw):
            s = datetime.now().replace(second=0, microsecond=0) + timedelta(hours=2)
            return {"items": [{"account": "t", "id": "e1", "title": "치과 예약", "start": s.isoformat(),
                               "end": (s + timedelta(hours=1)).isoformat(), "all_day": False, "location": "강남"}],
                    "errors": []}

    j = Jarvis(jcfg)
    try:
        j.registry.add(Cal(None))
        j.memory.remember_fact("[정결 님] 저녁 8시에 치지직 방송을 켠다")
        ini = j.proactive.initiative
        lines = ini.situation()
        print("상황:\n" + "\n".join(f"{i}. {l}" for i, l in enumerate(lines, 1)))
        ideas = ini.think(lines)
        for i in ideas:
            print("생각(근거 맞음):", i)
        for i in ini.dropped:
            print("버린 생각(근거와 안 맞음):", i)
        said = ini.tick(threshold=0.0, per_day=6)
        for t in said:
            print("먼저 한 말:", t)
        # 2시간 뒤 치과는 꼭 먼저 말해야 한다 (모델이 놓쳐도)
        assert any("치과" in t for t in said), said
    finally:
        j.close()


@pytest.mark.skipif(sys.platform != "win32" or "1.7b" not in os.environ.get("JARVIS_LANGUAGE_MODEL", ""),
                    reason="윈도우 + 1.7B 작업에서만 (qwen3-vl:2b 를 받음)")
def test_screenlog_describes_screen_with_vision(jcfg):
    """화면 뜻 이해 2단계: 화면 사진을 Qwen3-VL 이 보고 '지금 무엇을 하는 중인지' 한 문장으로 말하고, 그게 기억에 남는지."""
    pytest.importorskip("pywinauto")
    from pywinauto import Application, keyboard

    from jarvis.app import Jarvis
    from jarvis.mind.screenlog import ScreenLog

    j = Jarvis(jcfg)
    app = Application(backend="uia").start("notepad.exe")
    try:
        time.sleep(2)
        win = app.top_window()
        win.set_focus()
        win.maximize()
        keyboard.send_keys("Shopping list: milk, eggs, bread", with_spaces=True, pause=0.02)
        time.sleep(1)
        sl = ScreenLog(j, describe_minutes=0)
        import jarvis.core.activity as act
        idle = act.system_idle_seconds
        act.system_idle_seconds = lambda: 1.0
        try:
            got = sl.tick()
        finally:
            act.system_idle_seconds = idle
        print("남김:", got, "| 문제:", sl.last_error)
        ep = j.memory.recent(3, kind="activity")
        print("기억:", [e.context for e in ep])
        assert got and " — " in got, "화면 설명이 없음"
        assert got.split(" — ", 1)[1].strip()
    finally:
        app.kill()
        j.close()
