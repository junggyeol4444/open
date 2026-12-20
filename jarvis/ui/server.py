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

    def push(self, kind: str, text: str, keep: bool = True, **extra) -> dict:
        """keep=False: 인사처럼 대화 기록에 남길 필요 없는 것."""
        with self.cv:
            ev = {"id": len(self.items) + 1, "type": kind, "text": text, "t": time.time(), **extra}
            self.items.append(ev)
            self.cv.notify_all()
        if keep and self.data_dir is not None and kind in self.KEEP:
            from jarvis.mind.corpus import append

            append(self.data_dir, "ui", {"type": kind, "text": text, **{k: v for k, v in extra.items() if k in ("files", "voice")}})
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


class ChatApp:
    def __init__(self, jarvis_factory, port: int = 0) -> None:
        self.events = Events()
        self.token = secrets.token_urlsafe(16)
        self.j = jarvis_factory(ask=self.events.ask, notify=lambda m: self.events.push("notify", m))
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

            def do_GET(self):
                if self.path.split("?")[0] == "/":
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

        self.server = ThreadingHTTPServer(("127.0.0.1", port), H)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/"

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
        if source == "chat":
            self.events.push("user", text, files=[display_name(f) for f in files])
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
        self.events.push("reply", reply)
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
        from jarvis.core.part import Kind
        from jarvis.parts.audio import PushToTalk, record_until_silence
        from jarvis.parts.sherpa import has_sherpa, models_ready, record_with_vad

        try:
            hear, speak = self.j.registry.get(Kind.HEAR), self.j.registry.get(Kind.SPEAK)
        except Exception as e:
            self.voice_on = False
            self.events.push("notify", f"음성 부품이 없어서 켤 수 없어요: {e}")
            return
        try:
            wake = self.j.registry.get(Kind.WAKE)
        except Exception:
            wake = None
        ptt = PushToTalk(self.j.cfg.parts.hotkey)
        ptt.start()
        self.events.push("notify", "음성 대화 중이에요. \"자비스\"라고 부르거나 " + self.j.cfg.parts.hotkey + " 를 누르세요.")
        while self.voice_on and not self._stop.is_set():
            try:
                if wake is not None:
                    wake.wait(also=ptt.event)
                else:
                    ptt.event.wait(1.0)
                    if not ptt.event.is_set():
                        continue
                    ptt.event.clear()
                if not self.voice_on:
                    break
                speak.call(text="네")
                audio = record_with_vad(self.j.cfg.data_dir) if has_sherpa() and models_ready(self.j.cfg.data_dir) else record_until_silence()
                text = hear.call(audio=audio)
                if not text:
                    continue
                self.events.push("user", text, voice=True)
                reply = self.handle(text, source="voice")
                speak.call(text=reply[:300])
            except Exception as e:
                self.events.push("notify", f"음성 처리 문제: {e}")
                time.sleep(1)
        ptt.stop()

    def _heartbeat(self) -> None:
        interval = max(10.0, self.j.cfg.proactive.heartbeat_minutes * 60)
        while not self._stop.wait(interval):
            try:
                for m in self.j.tick():
                    self.events.push("proactive", m.text)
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
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def _prepare(self, open_window: bool) -> None:
        threading.Thread(target=self._heartbeat, daemon=True).start()
        if self.j.cfg.parts.watch_user:
            if self.j.start_watching():
                self.events.push("notify", "정결 님 조작을 보고 배우는 중이에요 (비밀번호 칸·로그인·은행·결제 창은 기록 안 함). 끄려면 '보고 배우기' 단추.")
        self.events.push("reply", "자비스예요. 무엇을 도와드릴까요? /도움 으로 명령어를 볼 수 있어요.", keep=False)
        if open_window:
            self.open_window()

    def serve(self, open_window: bool = True) -> None:
        self._prepare(open_window)
        print(f"채팅 창: {self.url}  (끄려면 이 창에서 Ctrl+C)")
        try:
            self.server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            self.close()

    def close(self) -> None:
        if self._stop.is_set():
            return
        self._stop.set()
        self.voice_on = False
        try:
            self.server.shutdown()
        except Exception:
            pass
        self.server.server_close()
        self.j.close()
