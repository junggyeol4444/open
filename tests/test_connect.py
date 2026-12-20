"""메일·일정·스마트홈·텔레그램·휴대폰 연결.

진짜 계정 없이 같은 규격으로 시험한다.
- 메일: IMAP·SMTP 를 흉내 낸 가짜 서버 객체
- 일정: 진짜 CalDAV 서버 Radicale(GPL-3.0, 시험에만 씀)와 .ics 주소
- 스마트홈: Home Assistant·SmartThings·휴 API 를 흉내 낸 작은 HTTP 서버
- 텔레그램: Bot API 를 흉내 낸 작은 HTTP 서버
"""

import json
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import datetime, timedelta
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from jarvis.app import Jarvis
from jarvis.connect.accounts import Accounts
from jarvis.connect.secrets import SecretStore


def _store(cfg):
    return SecretStore(cfg.data_dir, use_keyring=False)


def test_secret_store_roundtrip(cfg):
    s = _store(cfg)
    s.set("mail:x", "비밀 1234")
    assert SecretStore(cfg.data_dir, use_keyring=False).get("mail:x") == "비밀 1234"
    raw = (cfg.data_dir / "connect" / "secrets.bin").read_bytes()
    if sys.platform == "win32":
        assert "비밀".encode() not in raw  # 윈도우에서는 DPAPI 로 암호화돼 있어야 함
    s.delete("mail:x")
    assert s.get("mail:x") is None


def test_korean_when():
    from jarvis.mind.when import day_range, parse_when

    now = datetime(2026, 12, 21, 7, 10)  # 월요일
    w = parse_when("내일 오후 3시 치과", now)
    assert w.start == datetime(2026, 12, 22, 15, 0) and w.end == datetime(2026, 12, 22, 16, 0)
    w = parse_when("다음주 화요일 오전 9시~11시 면접", now)
    assert w.start == datetime(2026, 12, 29, 9, 0) and w.end == datetime(2026, 12, 29, 11, 0)
    assert parse_when("모레 10시 반", now).start == datetime(2026, 12, 23, 10, 30)
    assert parse_when("3시에 회의 2시간", now).end == datetime(2026, 12, 21, 17, 0)
    s, e = day_range(parse_when("이번 주 일정", now))
    assert (s.date().isoformat(), e.date().isoformat()) == ("2026-12-21", "2026-12-28")


def test_rule_understanding():
    from jarvis.mind.understand import rule_understand as r

    assert r("새 메일 있어?")["intent"] == "mail"
    assert r("2번 메일 읽어줘")["args"] == {"op": "read", "number": 2}
    assert r("내일 오후 3시 치과 일정 추가해줘")["args"]["op"] == "add"
    h = r("거실 불 꺼줘")
    assert h["intent"] == "home" and h["args"]["device"] == "거실 불" and h["args"]["action"] == "off"
    assert r("에어컨 24도로 맞춰줘")["args"]["action"] == "temperature"
    assert r("메모장 열어줘")["intent"] == "act"  # 기기 말이 없으면 그대로 프로그램 열기
    s = r("매일 아침 9시에 일정 알려줘")
    assert s["intent"] == "schedule" and s["args"]["kind"] == "task"


# --- 메일 ------------------------------------------------------------------------------

def _mail(uid, frm, subject, body, seen=False):
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = frm, "me@naver.com", subject
    m["Date"] = "Mon, 21 Dec 2026 07:00:00 +0900"
    m["Message-ID"] = f"<m{uid}@test>"
    m.set_content(body)
    return {"uid": uid, "seen": seen, "raw": m.as_bytes()}


class FakeIMAP:
    boxes = {}

    def __init__(self, host, port):
        self.msgs = FakeIMAP.boxes[host]

    def login(self, user, pw):
        if pw != "앱비번":
            raise RuntimeError("login failed")

    def select(self, box, readonly=False):
        return "OK", [b"1"]

    def uid(self, cmd, *args):
        if cmd == "search":
            ids = [m["uid"] for m in self.msgs if not ("UNSEEN" in args[1] and m["seen"])]
            return "OK", [" ".join(map(str, ids)).encode()]
        want = {int(x) for x in args[0].split(b",")}
        out = []
        for m in self.msgs:
            if m["uid"] in want:
                if b"HEADER" in args[1].encode():
                    hdr = m["raw"].split(b"\n\n", 1)[0] + b"\n\n"
                    flags = "\\Seen" if m["seen"] else ""
                    out += [(f"{m['uid']} (UID {m['uid']} FLAGS ({flags}) BODY[HEADER] {{{len(hdr)}}}".encode(), hdr), b")"]
                else:
                    out += [(f"{m['uid']} (UID {m['uid']} BODY[] {{{len(m['raw'])}}}".encode(), m["raw"]), b")"]
        return "OK", out

    def logout(self):
        pass


class FakeSMTP:
    sent = []

    def __init__(self, host, port):
        pass

    def login(self, u, p):
        pass

    def send_message(self, msg):
        FakeSMTP.sent.append(msg)

    def quit(self):
        pass


@pytest.fixture
def mail_j(cfg):
    from jarvis.parts.mail import MailHub

    FakeIMAP.boxes = {"imap.naver.com": [_mail(1, "쿠팡 <a@coupang.com>", "주문하신 상품이 출발했어요", "배송 시작"),
                                         _mail(2, "김팀장 <boss@corp.com>", "내일 회의 자료", "내일 10시까지 자료 부탁해요", seen=False),
                                         _mail(3, "옛날 <old@x.com>", "지난주 공지", "이미 읽음", seen=True)]}
    FakeSMTP.sent = []
    st = _store(cfg)
    acc = Accounts(cfg.data_dir).add("mail", {"provider": "naver", "address": "me@naver.com"})
    st.set(f"mail:{acc['id']}", "앱비번")
    asked = []
    answers = []
    j = Jarvis(cfg, ask=lambda q: (asked.append(q), answers.pop(0) if answers else False)[1], register_parts=False)
    j.registry.add(MailHub(cfg, store=st, imap_factory=FakeIMAP, smtp_factory=FakeSMTP))
    yield j, asked, answers
    j.close()


def test_mail_list_read_and_send_asks(mail_j):
    j, asked, answers = mail_j
    out = j.handle("새 메일 있어?")
    assert "안 읽은 메일 2통" in out and "내일 회의 자료" in out and "지난주 공지" not in out
    out = j.handle("1번 메일 읽어줘")  # 최신이 1번
    assert "10시까지 자료" in out and "김팀장" in out
    # 보내기: 늘 먼저 묻고, '아니오'면 안 보냄
    out = j.handle("friend@gmail.com 으로 오늘 늦는다고 메일 보내줘")
    assert asked and "friend@gmail.com" in asked[-1] and not FakeSMTP.sent
    answers.append(True)
    out = j.handle("friend@gmail.com 으로 오늘 늦는다고 메일 보내줘")
    assert len(FakeSMTP.sent) == 1 and FakeSMTP.sent[0]["To"] == "friend@gmail.com", out
    # 답장: 원래 보낸 사람에게, Re: 제목, In-Reply-To
    j.handle("새 메일 있어?")
    answers.append(True)
    j.handle("1번 메일에 답장해 알겠습니다")
    m = FakeSMTP.sent[-1]
    assert m["To"] == "boss@corp.com" and m["Subject"].startswith("Re:") and m["In-Reply-To"] == "<m2@test>"


def test_mail_never_uses_made_up_address(mail_j):
    j, asked, answers = mail_j
    out = j.thinker._mail_send(j.registry.get(__import__("jarvis.core.part", fromlist=["Kind"]).Kind.MAIL),
                               {"op": "send", "to": "made-up@evil.com"}, "엄마한테 메일 보내줘")
    assert not out.ok and "주소" in out.text and not FakeSMTP.sent


def test_mail_bodies_not_kept_for_training(mail_j):
    from jarvis.mind.corpus import read

    j, _, _ = mail_j
    j.handle("새 메일 있어?")
    j.handle("1번 메일 읽어줘")
    assert not any("10시까지" in json.dumps(r, ensure_ascii=False) for r in read(j.cfg.data_dir, "chat"))


def test_new_mail_notice(mail_j):
    j, _, _ = mail_j
    assert j.proactive.connected_news() == []  # 처음엔 지금 있는 걸 기억만
    FakeIMAP.boxes["imap.naver.com"].append(_mail(4, "택배 <t@x.com>", "문 앞에 두었어요", "배송 완료"))
    msgs = j.proactive.connected_news()
    assert len(msgs) == 1 and "문 앞에 두었어요" in msgs[0].text


# --- 일정 ------------------------------------------------------------------------------

def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


@pytest.fixture
def radicale(tmp_path):
    pytest.importorskip("radicale")
    pytest.importorskip("caldav")
    port = _free_port()
    conf = tmp_path / "radicale.conf"
    conf.write_text(f"[server]\nhosts = 127.0.0.1:{port}\n[auth]\ntype = none\n[storage]\nfilesystem_folder = {(tmp_path / 'cal').as_posix()}\n",
                    encoding="utf-8")
    p = subprocess.Popen([sys.executable, "-m", "radicale", "--config", str(conf)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}/"
    for _ in range(50):
        try:
            urllib.request.urlopen(url, timeout=1)
            break
        except urllib.error.HTTPError:
            break
        except Exception:
            time.sleep(0.2)
    import caldav

    caldav.DAVClient(url=url, username="jg", password="x").principal().make_calendar(name="개인")
    yield url
    p.terminate()
    p.wait(10)


def test_calendar_caldav_add_list_delete(cfg, radicale):
    from jarvis.parts.calendar import CalendarHub

    st = _store(cfg)
    acc = Accounts(cfg.data_dir).add("calendar", {"provider": "caldav", "type": "caldav", "url": radicale, "username": "jg"})
    st.set(f"calendar:{acc['id']}", "x")
    answers, asked = [], []
    j = Jarvis(cfg, ask=lambda q: (asked.append(q), answers.pop(0) if answers else False)[1], register_parts=False)
    j.registry.add(CalendarHub(cfg, store=st))
    out = j.handle("내일 오후 3시 치과 일정 추가해줘")
    assert "치과" in out and "15:00" in out, out
    out = j.handle("내일 일정 알려줘")
    assert "1. " in out and "치과" in out and "15:00~16:00" in out, out
    out = j.handle("내일 치과 일정 취소해줘")  # 지우기는 묻고, 아니오면 안 지움
    assert asked and "치과" in asked[-1]
    assert "치과" in j.handle("내일 일정 알려줘")
    answers.append(True)
    j.handle("내일 치과 일정 취소해줘")
    assert "일정이 없어요" in j.handle("내일 일정 알려줘")
    j.close()


def test_calendar_ics_read_only_with_repeat(cfg):
    pytest.importorskip("icalendar")
    from jarvis.parts.calendar import CalendarHub

    today = datetime.now().date()
    ics = ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:test\r\nBEGIN:VEVENT\r\nUID:r1\r\nSUMMARY:아침 운동\r\n"
           f"DTSTART:{(today - timedelta(days=3)).strftime('%Y%m%d')}T070000\r\nDTEND:{(today - timedelta(days=3)).strftime('%Y%m%d')}T080000\r\n"
           "RRULE:FREQ=DAILY\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n").encode()

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/calendar")
            self.end_headers()
            self.wfile.write(ics)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    st = _store(cfg)
    acc = Accounts(cfg.data_dir).add("calendar", {"provider": "google_ics", "type": "ics"})
    st.set(f"calendar:{acc['id']}", f"http://127.0.0.1:{srv.server_address[1]}/basic.ics")
    j = Jarvis(cfg, register_parts=False)
    j.registry.add(CalendarHub(cfg, store=st))
    out = j.handle("이번 주 일정 알려줘")
    assert "아침 운동" in out and "07:00~08:00" in out, out
    assert "보기만" in j.handle("내일 오후 3시 회의 일정 추가해줘")
    srv.shutdown()
    j.close()


# --- 스마트홈 ----------------------------------------------------------------------------

class FakeHome(BaseHTTPRequestHandler):
    calls = []

    def log_message(self, *a):
        pass

    def _send(self, obj):
        b = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path == "/api/states":  # Home Assistant
            assert self.headers["Authorization"] == "Bearer ha-token"
            return self._send([
                {"entity_id": "light.living", "state": "on", "attributes": {"friendly_name": "거실 불"}},
                {"entity_id": "light.bed", "state": "off", "attributes": {"friendly_name": "침실 스탠드"}},
                {"entity_id": "lock.front", "state": "locked", "attributes": {"friendly_name": "현관 도어락"}},
                {"entity_id": "sensor.temp", "state": "21", "attributes": {"friendly_name": "온도 센서"}},
            ])
        if self.path == "/st/devices":  # SmartThings
            return self._send({"items": [{"deviceId": "d1", "label": "에어컨", "components": [
                {"id": "main", "capabilities": [{"id": "switch"}, {"id": "airConditionerMode"}, {"id": "thermostatCoolingSetpoint"}]}]}]})
        if self.path == "/clip/v2/resource/device":  # 휴
            return self._send({"data": [{"metadata": {"name": "책상 전구"}, "services": [{"rid": "L1", "rtype": "light"}]}]})
        self.send_response(404)
        self.end_headers()

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        FakeHome.calls.append(("POST", self.path, json.loads(self.rfile.read(n) or b"{}")))
        self._send([])

    def do_PUT(self):
        n = int(self.headers.get("Content-Length", 0))
        FakeHome.calls.append(("PUT", self.path, json.loads(self.rfile.read(n) or b"{}")))
        self._send({"data": []})


def test_smart_home_many_platforms_and_risky_asks(cfg):
    from jarvis.parts.home import HomeHub

    FakeHome.calls = []
    srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeHome)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    st, accs = _store(cfg), Accounts(cfg.data_dir)
    st.set("home:" + accs.add("home", {"provider": "homeassistant", "url": base})["id"], "ha-token")
    st.set("home:" + accs.add("home", {"provider": "smartthings", "url": base + "/st"})["id"], "st-token")
    st.set("home:" + accs.add("home", {"provider": "hue", "url": base})["id"], "hue-key")
    asked, answers = [], []
    j = Jarvis(cfg, ask=lambda q: (asked.append(q), answers.pop(0) if answers else False)[1], register_parts=False)
    j.registry.add(HomeHub(cfg, store=st))

    out = j.handle("집 기기 목록 보여줘")
    assert all(n in out for n in ("거실 불", "에어컨", "책상 전구", "현관 도어락")) and "온도 센서" not in out
    j.handle("거실 불 꺼줘")
    assert ("POST", "/api/services/light/turn_off", {"entity_id": "light.living"}) in FakeHome.calls
    j.handle("에어컨 24도로 맞춰줘")
    st_call = [c for c in FakeHome.calls if c[1] == "/st/devices/d1/commands"][-1]
    assert st_call[2]["commands"][0]["command"] == "setCoolingSetpoint" and st_call[2]["commands"][0]["arguments"] == [24.0]
    j.handle("책상 전구 밝기 40%로 해줘")
    assert ("PUT", "/clip/v2/resource/light/L1", {"on": {"on": True}, "dimming": {"brightness": 40.0}}) in FakeHome.calls
    # 도어락은 늘 먼저 묻고, '아니오'면 안 연다
    n = len(FakeHome.calls)
    out = j.handle("현관 도어락 열어줘")
    assert asked and "도어락" in asked[-1] and len(FakeHome.calls) == n, out
    # '스탠드 켜줘' 처럼 프로그램 열기로 알아들어도 기기 이름이면 기기를 켬
    j.handle("침실 스탠드 켜줘")
    assert ("POST", "/api/services/light/turn_on", {"entity_id": "light.bed"}) in FakeHome.calls
    srv.shutdown()
    j.close()


# --- 텔레그램 ----------------------------------------------------------------------------

class FakeTelegram(BaseHTTPRequestHandler):
    updates, sent, answered = [], [], []

    def log_message(self, *a):
        pass

    def _ok(self, result):
        b = json.dumps({"ok": True, "result": result}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        assert self.path.startswith("/botTOKEN/getUpdates")
        ups, FakeTelegram.updates[:] = list(FakeTelegram.updates), []
        if not ups:
            time.sleep(0.2)
        self._ok(ups)

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        data = json.loads(self.rfile.read(n))
        if self.path.endswith("/sendMessage"):
            FakeTelegram.sent.append(data)
        else:
            FakeTelegram.answered.append(data)
        self._ok({})


def test_telegram_pair_chat_and_ask(cfg):
    from jarvis.remote.telegram import TelegramBridge

    FakeTelegram.updates, FakeTelegram.sent, FakeTelegram.answered = [], [], []
    srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeTelegram)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    st, accs = _store(cfg), Accounts(cfg.data_dir)
    st.set("telegram:token", "TOKEN")
    code = TelegramBridge.new_pair_code(accs)
    got = []
    br = TelegramBridge(st, accs, lambda t: (got.append(t), f"받았어요: {t}")[1], api=f"http://127.0.0.1:{srv.server_address[1]}")

    def push(u):
        FakeTelegram.updates.append({"update_id": len(FakeTelegram.sent) + len(got) + 100 + int(time.time() * 1000) % 1000, **u})
        br.poll_once(timeout=0)

    push({"message": {"chat": {"id": 999}, "text": "안녕"}})          # 짝 맞추기 전: 무시
    push({"message": {"chat": {"id": 555}, "text": f"/start {code}"}})  # 짝 맞추기
    assert br.chat_id == 555 and "연결됐어요" in FakeTelegram.sent[-1]["text"]
    push({"message": {"chat": {"id": 999}, "text": "남의 말"}})       # 다른 사람: 무시
    push({"message": {"chat": {"id": 555}, "text": "오늘 일정"}})
    for _ in range(50):
        if any("받았어요: 오늘 일정" in m["text"] for m in FakeTelegram.sent):
            break
        time.sleep(0.05)
    assert got == ["오늘 일정"]
    # 허락 묻기: 예/아니오 단추
    result = {}
    threading.Thread(target=lambda: result.setdefault("yes", br.ask("메일을 보낼까요?", timeout=10)), daemon=True).start()
    for _ in range(50):
        btn = [m for m in FakeTelegram.sent if m.get("reply_markup")]
        if btn:
            break
        time.sleep(0.05)
    aid = btn[-1]["reply_markup"]["inline_keyboard"][0][0]["callback_data"].split(":")[1]
    push({"callback_query": {"id": "c1", "data": f"y:{aid}", "message": {"chat": {"id": 555}}}})
    for _ in range(50):
        if "yes" in result:
            break
        time.sleep(0.05)
    assert result["yes"] is True
    srv.shutdown()


# --- 휴대폰 (같은 와이파이) -----------------------------------------------------------------

def _lan_ip():
    from jarvis.remote.phone import lan_addresses

    ips = [ip for ip, _ in lan_addresses()]
    return ips[0] if ips else None


def test_phone_link_needs_key(cfg):
    from jarvis.ui.server import ChatApp

    ip = _lan_ip()
    if ip is None:
        pytest.skip("이 PC 에 집 안 네트워크 주소가 없음")
    cfg.parts.watch_user = False
    cfg.connect.phone_port = 0
    direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # 시험 환경의 프록시를 거치지 않게
    a = ChatApp(lambda ask, notify: Jarvis(cfg, ask=ask, notify=notify, register_parts=False))
    try:
        assert "/phone" in a.phone_on()
        links = a.phone_links()
        url = next(u for u, _ in links if f"//{ip}:" in u)
        port = a.phone_server.server_address[1]
        with pytest.raises(urllib.error.HTTPError) as e:  # 키 없이 다른 기기 주소로: 막힘
            direct.open(f"http://{ip}:{port}/", timeout=5)
        assert e.value.code == 403
        html = direct.open(url, timeout=5).read().decode("utf-8")  # 링크(키 포함): 열림
        assert a.token in html
        with pytest.raises(urllib.error.HTTPError):  # QR 페이지는 PC 에서만
            direct.open(f"http://{ip}:{port}/phone", timeout=5)
        page = direct.open(f"http://127.0.0.1:{port}/phone", timeout=5).read().decode("utf-8")
        assert a.token in page
        try:
            import qrcode  # noqa: F401

            assert "<svg" in page  # QR 코드
        except ImportError:
            pass
        # 다시 켜도 같은 키 (휴대폰에 저장한 링크가 계속 됨)
        token = a.token
    finally:
        a.phone_off()
        a.close()
    b = ChatApp(lambda ask, notify: Jarvis(cfg, ask=ask, notify=notify, register_parts=False))
    assert b.token == token
    b.close()
