"""채팅 창 서버.

내 PC 안(127.0.0.1)에서만 열리는 작은 웹 서버 + 채팅 화면(index.html).
윈도우에서는 엣지의 앱 모드(--app)로 띄워서 주소창 없는 프로그램 창처럼 보인다 (엣지는 윈도우 10/11 기본 포함).
- 글로 대화, / 명령어, 허락 묻기(예/아니오 단추), 알림, 먼저 말 걸기
- 음성 켜기: "자비스" 호출어·단축키로 말로도 대화 (말한 것과 대답이 채팅 창에도 나옴)
- 보고 배우기 켜기·끄기, 자체 모델 상태 보기
다른 웹 페이지가 이 서버를 부르지 못하게, 창을 열 때 만든 비밀 토큰이 있어야 API 가 동작한다.
"""

from __future__ import annotations

import json
import logging
import secrets
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from jarvis.commands import run_command
from jarvis.mind.files import display_name

log = logging.getLogger(__name__)
PAGE = Path(__file__).with_name("index.html")


class Events:
    """채팅 창으로 보낼 일들 (긴 폴링으로 가져감)."""

    KEEP = {"user", "reply", "proactive"}  # 대화 기록으로 남기는 종류

    def __init__(self, data_dir=None) -> None:
        self.data_dir = data_dir
        self.items: list[dict] = []
        self.cv = threading.Condition()
        self.answers: dict[str, bool] = {}
        self.answer_cv = threading.Condition()
        self.listeners: list = []   # 구석 표시 같은 곳에도 알리기

    def push(self, kind: str, text: str, keep: bool = True, **extra) -> dict:
        """keep=False: 인사처럼 대화 기록에 남길 필요 없는 것."""
        with self.cv:
            ev = {"id": len(self.items) + 1, "type": kind, "text": text, "t": time.time(), **extra}
            self.items.append(ev)
            self.cv.notify_all()
        for fn in list(self.listeners):
            try:
                fn(ev)
            except Exception as e:
                log.debug("알림 받는 곳 실패: %s", e)
        if keep and self.data_dir is not None and kind in self.KEEP:
            from jarvis.mind.corpus import append

            append(self.data_dir, "ui", {"type": kind, "text": text, **{k: v for k, v in extra.items() if k in ("files", "voice", "phone")}})
        return ev

    def after(self, n: int, wait: float = 25.0) -> list[dict]:
        with self.cv:
            if len(self.items) <= n:
                self.cv.wait(timeout=wait)
            return self.items[n:]

    def ask(self, question: str, timeout: float = 300.0) -> bool:
        ask_id = secrets.token_hex(4)
        self.push("ask", question, ask_id=ask_id)
        end = time.monotonic() + timeout
        with self.answer_cv:
            while ask_id not in self.answers:
                left = end - time.monotonic()
                if left <= 0:
                    self.push("notify", "대답이 없어서 하지 않았어요.")
                    return False
                self.answer_cv.wait(timeout=left)
            return self.answers.pop(ask_id)

    def answer(self, ask_id: str, yes: bool) -> None:
        with self.answer_cv:
            self.answers[ask_id] = yes
            self.answer_cv.notify_all()


class _Streamer:
    """대답 조각을 0.1초씩 모아서 채팅 창에 보낸다 (조각마다 보내면 너무 잦아서)."""

    def __init__(self, events: Events) -> None:
        self.events = events
        self.buf: list[str] = []
        self.last = 0.0
        self.lock = threading.Lock()

    def __call__(self, piece: str) -> None:
        with self.lock:
            self.buf.append(piece)
            if time.monotonic() - self.last >= 0.1:
                self._send()

    def _send(self) -> None:
        if self.buf:
            self.events.push("delta", "".join(self.buf))
            self.buf = []
        self.last = time.monotonic()

    def flush(self) -> None:
        with self.lock:
            self._send()


PHONE_PAGE = """<!doctype html><html lang="ko"><meta charset="utf-8"><title>휴대폰으로 자비스</title>
<style>body{font-family:'Malgun Gothic',system-ui,sans-serif;max-width:720px;margin:24px auto;padding:0 16px;line-height:1.6}
.box{border:1px solid #ddd;border-radius:12px;padding:14px;margin:12px 0}.box svg{width:200px;height:200px}code{word-break:break-all}</style>
<h2>휴대폰에서 자비스 쓰기</h2>__BODY__</html>"""


class ChatApp:
    def __init__(self, jarvis_factory, port: int = 0) -> None:
        self.events = Events()
        self._origin = threading.local()   # 지금 일을 시킨 곳 (창 / 텔레그램)
        self.telegram = None
        self.phone_server = None
        self.j = jarvis_factory(ask=self._ask, notify=lambda m: self.events.push("notify", m))
        from jarvis.connect.accounts import Accounts
        from jarvis.connect.secrets import SecretStore

        self.store = SecretStore(self.j.cfg.data_dir)
        self.accounts = Accounts(self.j.cfg.data_dir)
        # 휴대폰에 저장한 링크가 다시 켜도 되도록 비밀 키를 유지
        self.token = self.store.get("ui:token") or secrets.token_urlsafe(24)
        self.store.set("ui:token", self.token)
        self.events.data_dir = self.j.cfg.data_dir
        self.inbox = self.j.cfg.data_dir / "inbox"
        self.started = time.time()
        self.voice_on = False
        self._voice_thread = None
        self._stop = threading.Event()
        app = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _json(self, code: int, obj) -> None:
                body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _ok_token(self) -> bool:
                return secrets.compare_digest(self.headers.get("X-Jarvis-Token", ""), app.token)

            def _local(self) -> bool:
                return self.client_address[0] in ("127.0.0.1", "::1")

            def _html(self, code: int, html: str) -> None:
                body = html.encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                from urllib.parse import parse_qs, urlparse

                u = urlparse(self.path)
                if u.path == "/manifest.json":
                    return self._json(200, {"name": "자비스", "short_name": "자비스", "start_url": "/", "display": "standalone",
                                            "background_color": "#16181d", "theme_color": "#2563eb"})
                if u.path == "/phone":
                    if not self._local():
                        return self._json(403, {"error": "PC 에서만 볼 수 있어요"})
                    return self._html(200, app.phone_page())
                if u.path == "/":
                    k = (parse_qs(u.query).get("k") or [""])[0]
                    if not self._local() and not secrets.compare_digest(k, app.token):
                        return self._html(403, "<meta charset=utf-8><p>PC 의 자비스가 보여 준 링크(QR 코드)로 열어 주세요.</p>")
                    html = PAGE.read_text(encoding="utf-8").replace("__TOKEN__", app.token)
                    body = html.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                if not self._ok_token():
                    return self._json(403, {"error": "token"})
                if self.path.startswith("/api/events"):
                    n = int(self.path.split("after=")[-1]) if "after=" in self.path else 0
                    return self._json(200, app.events.after(n))
                if self.path == "/api/status":
                    return self._json(200, app.status())
                if self.path.startswith("/api/history"):
                    before = float(self.path.split("before=")[-1]) if "before=" in self.path else app.started
                    return self._json(200, app.history(before))
                self._json(404, {})

            def do_POST(self):
                if not self._ok_token():
                    return self._json(403, {"error": "token"})
                n = int(self.headers.get("Content-Length", "0") or 0)
                if self.path == "/api/upload":
                    if n > 50 * 2**20:
                        return self._json(413, {"error": "50MB 넘는 파일은 못 받아요"})
                    from urllib.parse import unquote

                    name = unquote(self.headers.get("X-File-Name", "file"))
                    return self._json(200, {"path": app.save_upload(name, self.rfile.read(n))})
                data = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
                if self.path == "/api/send":
                    text = str(data.get("text", "")).strip()
                    files = [str(f) for f in data.get("files", []) if app.is_upload(str(f))]
                    if text or files:
                        threading.Thread(target=app.handle, args=(text,), kwargs={"files": files}, daemon=True).start()
                    return self._json(200, {"ok": True})
                if self.path == "/api/answer":
                    app.events.answer(str(data.get("ask_id", "")), bool(data.get("yes")))
                    return self._json(200, {"ok": True})
                if self.path == "/api/toggle":
                    return self._json(200, {"text": app.toggle(str(data.get("what", "")))})
                self._json(404, {})

        self._handler = H
        self._serving = False
        self.server = ThreadingHTTPServer(("127.0.0.1", port), H)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/"

    # --- 허락 묻기: 텔레그램에서 시킨 일은 텔레그램으로, 나머지는 창으로 ------------------
    def _ask(self, question: str) -> bool:
        if getattr(self._origin, "src", "") == "telegram" and self.telegram is not None:
            return self.telegram.ask(question)
        return self.events.ask(question)

    # --- 휴대폰 ------------------------------------------------------------
    def phone_links(self) -> list[tuple[str, str]]:
        from jarvis.remote.phone import lan_addresses

        if self.phone_server is None:
            return []
        port = self.phone_server.server_address[1]
        bind = self.phone_server.server_address[0]
        addrs = lan_addresses() if bind in ("0.0.0.0", "") else [(bind, "지정한 주소")]
        return [(f"http://{ip}:{port}/?k={self.token}", label) for ip, label in addrs]

    def phone_on(self) -> str:
        if self.phone_server is not None:
            return self.phone_text()
        cc = self.j.cfg.connect
        try:
            self.phone_server = ThreadingHTTPServer((cc.phone_bind, cc.phone_port), self._handler)
        except OSError as e:
            return f"휴대폰용 주소를 열지 못했어요 ({cc.phone_bind}:{cc.phone_port}): {e}"
        threading.Thread(target=self.phone_server.serve_forever, daemon=True).start()
        self.accounts.set_extra("phone_lan", True)
        return self.phone_text()

    def phone_off(self) -> str:
        if self.phone_server is not None:
            self.phone_server.shutdown()
            self.phone_server.server_close()
            self.phone_server = None
        self.accounts.set_extra("phone_lan", False)
        return "휴대폰용 주소를 닫았어요. 이제 이 PC 에서만 열려요."

    def phone_text(self) -> str:
        links = self.phone_links()
        lines = ["휴대폰용 주소가 열려 있어요. PC 에서 아래 주소를 열면 QR 코드가 보여요 (휴대폰 카메라로 찍으면 열림):",
                 self.url.rstrip("/") + "/phone"]
        if not any("Tailscale" in l for _, l in links):
            lines.append("밖(데이터)에서도 쓰려면 PC 와 휴대폰에 Tailscale 을 깔고 같은 계정으로 로그인하세요. 그러면 Tailscale 주소가 여기에 생겨요.")
        tg = (self.accounts.get_extra("telegram") or {}).get("chat_id")
        lines.append("텔레그램: " + ("연결됨 (밖에서도 대화 가능)" if tg else "`연결.bat` > 텔레그램 연결로 붙이면 공유기 설정 없이 밖에서도 대화할 수 있어요."))
        lines.append("처음 열 때 윈도우 방화벽이 물으면 '개인 네트워크'만 허용해 주세요.")
        return "\n".join(lines)

    def phone_page(self) -> str:
        from html import escape

        from jarvis.remote.phone import qr_svg

        links = self.phone_links()
        if not links:
            body = "<p>휴대폰용 주소가 닫혀 있어요. 채팅 창에 <b>/휴대폰 켜기</b> 라고 보내 주세요.</p>"
        else:
            body = "".join(f"<div class=box><b>{escape(label)}</b><br>{qr_svg(url)}<br><code>{escape(url)}</code></div>" for url, label in links)
            body += ("<p>이 링크에는 비밀 키가 들어 있어요. 다른 사람에게 보내지 마세요. 휴대폰 크롬 메뉴의 '홈 화면에 추가'로 앱처럼 쓸 수 있어요.</p>"
                     "<p>밖에서: PC 와 휴대폰에 Tailscale 을 깔고 같은 계정으로 로그인하면 'Tailscale' 주소가 생겨요.</p>")
        return PHONE_PAGE.replace("__BODY__", body)

    def phone_command(self, text: str) -> str:
        if "끄기" in text or "닫" in text:
            return self.phone_off()
        if "켜기" in text or "열" in text:
            return self.phone_on()
        return self.phone_text() if self.phone_server else "휴대폰용 주소가 닫혀 있어요. '/휴대폰 켜기' 로 열 수 있어요 (같은 와이파이·Tailscale)."

    # --- 텔레그램 -----------------------------------------------------------
    def start_telegram(self, api: str | None = None, poll_timeout: int = 50) -> bool:
        from jarvis.remote.telegram import API, TelegramBridge

        if not self.j.cfg.connect.telegram:
            return False
        br = TelegramBridge(self.store, self.accounts, lambda t: self.handle(t, source="telegram"), api or API)
        if not br.available():
            return False
        self.telegram = br
        br.start(poll_timeout)
        return True

    def _away_minutes(self) -> float:
        from jarvis.core.activity import system_idle_seconds

        s = system_idle_seconds()
        return (time.time() - self.j.thinker.last_input_time) / 60 if s is None else s / 60

    # --- 일 처리 ---------------------------------------------------------
    # --- 파일 -------------------------------------------------------------
    def save_upload(self, name: str, data: bytes) -> str:
        import re as _re

        safe = _re.sub(r'[\\/:*?"<>|]+', "_", Path(name).name)[:120] or "file"
        self.inbox.mkdir(parents=True, exist_ok=True)
        p = self.inbox / f"{time.strftime('%Y%m%d-%H%M%S')}_{secrets.token_hex(2)}_{safe}"
        p.write_bytes(data)
        return str(p)

    def is_upload(self, path: str) -> bool:
        try:
            return Path(path).resolve().parent == self.inbox.resolve() and Path(path).exists()
        except Exception:
            return False

    # --- 대화 기록 ----------------------------------------------------------
    def history(self, before: float, limit: int = 100) -> list[dict]:
        """before 보다 앞선 대화 기록 (오래된 순). 지난 대화도 다시 열면 보인다."""
        from jarvis.mind.corpus import read

        rows = [r for r in read(self.j.cfg.data_dir, "ui") if r.get("t", 0) < before]
        return rows[-limit:]

    # --- 일 처리 ---------------------------------------------------------
    def handle(self, text: str, source: str = "chat", files: list[str] | None = None) -> str:
        files = files or []
        self._origin.src = source
        if source == "chat":
            self.events.push("user", text, files=[display_name(f) for f in files])
        elif source == "telegram":
            self.events.push("user", text, phone=True)
        if text.startswith("/휴대폰"):
            reply = self.phone_command(text)
            self.events.push("reply", reply)
            return reply
        self.events.push("status", "생각하는 중...")
        stream = _Streamer(self.events)
        try:
            out = None if files else run_command(self.j, text)
            if out is not None:
                reply = out
            elif files:
                reply = self.j.handle_files(text, files, stream=stream)
            else:
                reply = self.j.handle(text, stream=stream)
        except Exception as e:
            log.exception("처리 실패")
            reply = f"하다가 문제가 생겼어요: {e}"
        finally:
            stream.flush()
        th = getattr(self.j, "thinker", None)
        self.events.push("reply", reply, keep=not (th is not None and getattr(th, "last_private", False)))
        if th is not None:
            th.last_private = False
        router = getattr(self.j, "router", None)
        while router is not None and router.notes:
            self.events.push("notify", router.notes.pop(0))
        return reply

    def status(self) -> dict:
        w = getattr(self.j, "watcher", None)
        return {"voice": self.voice_on, "watch": bool(w and w.on), "watch_count": w.count if w else 0,
                "parts": [d["name"] for d in self.j.doctor() if d["available"]]}

    def toggle(self, what: str) -> str:
        if what == "watch":
            return run_command(self.j, "/보고배우기")
        if what == "voice":
            if self.voice_on:
                self.voice_on = False
                return "음성 대화를 껐어요."
            self.voice_on = True
            self._voice_thread = threading.Thread(target=self._voice_loop, daemon=True)
            self._voice_thread.start()
            return "음성 대화를 켰어요."
        return "?"

    def _voice_loop(self) -> None:
        from jarvis.parts.audio import PushToTalk
        from jarvis.voice import VoiceSession

        def on_event(kind, text):
            if kind == "voice_state":   # 듣는 중·말하는 중 같은 것은 구석 표시에만
                if self.overlay is not None:
                    self.overlay.model.set_state(text)
                return
            self.events.push(kind, text, voice=True)

        vs = VoiceSession(self.j, handle=lambda t: self.handle(t, source="voice"), on_event=on_event)
        try:
            vs.parts()
        except Exception as e:
            self.voice_on = False
            self.events.push("notify", f"음성 부품이 없어서 켤 수 없어요: {e}")
            return
        ptt = PushToTalk(self.j.cfg.parts.hotkey)
        ptt.start()
        self.events.push("notify", "음성 대화 중이에요. \"자비스\"라고 부르거나 " + self.j.cfg.parts.hotkey + " 를 누르세요.")
        while self.voice_on and not self._stop.is_set():
            try:
                vs.once(hotkey_event=ptt.event)
            except Exception as e:
                self.events.push("notify", f"음성 처리 문제: {e}")
                if "PortAudio" in str(e) or "device" in str(e).lower():
                    self.events.push("notify", "마이크를 못 찾았어요. 윈도우 설정 > 소리에서 입력 장치를 확인해 주세요. 음성을 끌게요.")
                    self.voice_on = False
                    break
                time.sleep(1)
        ptt.stop()

    def _heartbeat(self) -> None:
        interval = max(10.0, self.j.cfg.proactive.heartbeat_minutes * 60)
        while not self._stop.wait(interval):
            try:
                away = self._away_minutes() >= 10
                for m in self.j.tick():
                    self.events.push("proactive", m.text)
                    if away and self.telegram is not None and self.telegram.chat_id:
                        try:  # PC 앞에 안 계시면 휴대폰으로도
                            self.telegram.send(m.text)
                        except Exception as e:
                            log.info("텔레그램 알림 실패: %s", e)
            except Exception as e:
                log.warning("하트비트 실패: %s", e)

    # --- 띄우기 ------------------------------------------------------------
    def open_window(self) -> None:
        url = self.url
        if sys.platform == "win32":
            try:  # 엣지 앱 모드: 주소창 없는 창
                subprocess.Popen(["cmd", "/c", "start", "", "msedge", f"--app={url}", "--window-size=520,820"],
                                 creationflags=0x08000000)
                return
            except Exception:
                pass
        webbrowser.open(url)

    def start_background(self, open_window: bool = False) -> None:
        """서버를 뒤에서 돌린다 (알림 영역 아이콘과 같이 쓸 때)."""
        self._prepare(open_window)
        self._serving = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def _alert(self, text: str) -> None:
        """타이머·알람이 울릴 때: 채팅 창에 알리고, 자리에 안 계시면 휴대폰(텔레그램)으로도."""
        self.events.push("proactive", text)
        if self._away_minutes() >= 10 and self.telegram is not None and self.telegram.chat_id:
            try:
                self.telegram.send(text)
            except Exception as e:
                log.info("텔레그램 알람 실패: %s", e)

    overlay = None

    def start_overlay(self) -> str:
        """화면 구석 자비스 표시를 켠다."""
        from jarvis.ui.overlay import Overlay, OverlayModel

        if self.overlay is None:
            mem = self.j.memory

            def next_reminder():
                up = mem.upcoming_reminders(time.time() + 86400)
                return up[0] if up else None

            p = self.j.cfg.parts
            self.overlay = Overlay(OverlayModel(next_reminder=next_reminder), corner=p.overlay_corner,
                                   click_through=p.overlay_click_through)
            self.events.listeners.append(self.overlay.model.on_event)
            self.j.overlay = self.overlay
        if not self.overlay.start():
            return f"구석 표시를 못 켰어요: {self.overlay.last_error}"
        self.overlay.show(True)
        return "화면 구석에 자비스 표시를 켰어요."

    def _prepare(self, open_window: bool) -> None:
        threading.Thread(target=self._heartbeat, daemon=True).start()
        if self.j.cfg.parts.overlay and sys.platform == "win32":
            log.info(self.start_overlay())
        self.j.start_alarms(self._alert)
        if self.j.cfg.connect.phone_lan or self.accounts.get_extra("phone_lan"):
            log.info(self.phone_on())
        if self.start_telegram():
            self.events.push("notify", "텔레그램과 연결돼 있어요. 밖에서도 휴대폰으로 대화할 수 있어요.")
        if self.j.cfg.parts.watch_user:
            if self.j.start_watching():
                self.events.push("notify", "정결 님 조작을 보고 배우는 중이에요 (비밀번호 칸·로그인·은행·결제 창은 기록 안 함). 끄려면 '보고 배우기' 단추.")
        self.events.push("reply", "자비스예요. 무엇을 도와드릴까요? /도움 으로 명령어를 볼 수 있어요.", keep=False)
        if open_window:
            self.open_window()

    def serve(self, open_window: bool = True) -> None:
        self._prepare(open_window)
        print(f"채팅 창: {self.url}  (끄려면 이 창에서 Ctrl+C)")
        self._serving = True
        try:
            self.server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            self._serving = False  # 여기 왔으면 이미 멈춘 상태
            self.close()

    def close(self) -> None:
        if self._stop.is_set():
            return
        self._stop.set()
        self.voice_on = False
        if self.overlay is not None:
            self.overlay.stop()
        if self.telegram is not None:
            self.telegram.stop()
        if self.phone_server is not None:
            try:
                self.phone_server.shutdown()
                self.phone_server.server_close()
            except Exception:
                pass
        if self._serving:  # serve_forever 를 안 돌렸으면 shutdown 은 끝없이 기다림
            try:
                self.server.shutdown()
            except Exception:
                pass
        self.server.server_close()
        self.j.close()
