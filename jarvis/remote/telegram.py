"""텔레그램 봇으로 밖에서 자비스와 대화.

- 공유기 포트를 열 필요가 없다: 자비스가 텔레그램 서버에 '새 메시지 있나' 하고 물어보는 방식(getUpdates 긴 폴링).
- 짝 맞추기: `jarvis 연결` 이 보여 준 코드로 '/start 코드' 를 보낸 대화방 하나만 받는다. 다른 사람이 봇을 찾아도 무시.
- 허락 묻기(메일 보내기 등)는 예/아니오 단추로 온다.
- 봇 토큰은 SecretStore 에만 둔다.
Telegram Bot API (core.telegram.org/bots/api): getUpdates, sendMessage, inline_keyboard, answerCallbackQuery.
"""

from __future__ import annotations

import json
import logging
import secrets
import threading
import time
import urllib.parse
import urllib.request

log = logging.getLogger(__name__)
API = "https://api.telegram.org"


class TelegramBridge:
    def __init__(self, store, accounts, handle, api: str = API) -> None:
        self.store, self.accounts, self.handle = store, accounts, handle
        self.api = api.rstrip("/")
        self.offset = 0
        self._stop = threading.Event()
        self._asks: dict[str, dict] = {}
        self._lock = threading.Lock()
        self.thread: threading.Thread | None = None

    # --- 짝 맞추기 ---------------------------------------------------------------
    @staticmethod
    def new_pair_code(accounts) -> str:
        code = f"{secrets.randbelow(10**6):06d}"
        tg = accounts.get_extra("telegram") or {}
        tg.update({"pair_code": code, "pair_until": time.time() + 3600})
        accounts.set_extra("telegram", tg)
        return code

    @property
    def chat_id(self):
        return (self.accounts.get_extra("telegram") or {}).get("chat_id")

    def available(self) -> bool:
        return bool(self.store.get("telegram:token"))

    # --- API ---------------------------------------------------------------------
    def _url(self, method: str) -> str:
        return f"{self.api}/bot{self.store.get('telegram:token')}/{method}"

    def _post(self, method: str, data: dict, timeout: float = 30):
        req = urllib.request.Request(self._url(method), data=json.dumps(data).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            out = json.loads(r.read().decode("utf-8"))
        if not out.get("ok"):
            raise RuntimeError(out.get("description", "텔레그램 오류"))
        return out["result"]

    def send(self, text: str, buttons: list | None = None, chat_id=None) -> None:
        chat_id = chat_id or self.chat_id
        if not chat_id:
            return
        for i in range(0, max(1, len(text)), 4000):  # 한 메시지 최대 4096자
            data = {"chat_id": chat_id, "text": text[i:i + 4000] or "(빈 답)"}
            if buttons and i + 4000 >= len(text):
                data["reply_markup"] = {"inline_keyboard": [buttons]}
            self._post("sendMessage", data)

    # --- 허락 묻기 ---------------------------------------------------------------
    def ask(self, question: str, timeout: float = 300) -> bool:
        aid = secrets.token_hex(4)
        ev = {"event": threading.Event(), "yes": False}
        with self._lock:
            self._asks[aid] = ev
        self.send("허락이 필요해요\n" + question, [{"text": "예", "callback_data": f"y:{aid}"},
                                                  {"text": "아니오", "callback_data": f"n:{aid}"}])
        ev["event"].wait(timeout)
        with self._lock:
            self._asks.pop(aid, None)
        return ev["yes"]

    # --- 받기 --------------------------------------------------------------------
    def _on_update(self, u: dict) -> None:
        cq = u.get("callback_query")
        if cq:
            if (cq.get("message", {}).get("chat", {}) or {}).get("id") != self.chat_id:
                return
            yes, _, aid = (cq.get("data") or "").partition(":")
            with self._lock:
                ev = self._asks.get(aid)
            if ev:
                ev["yes"] = yes == "y"
                ev["event"].set()
            try:
                self._post("answerCallbackQuery", {"callback_query_id": cq["id"], "text": "예" if yes == "y" else "아니오"})
            except Exception:
                pass
            return
        msg = u.get("message") or {}
        chat = (msg.get("chat") or {}).get("id")
        text = (msg.get("text") or "").strip()
        if not chat or not text:
            return
        if self.chat_id is None:
            tg = self.accounts.get_extra("telegram") or {}
            if text == f"/start {tg.get('pair_code')}" and time.time() < tg.get("pair_until", 0):
                tg = {"chat_id": chat}
                self.accounts.set_extra("telegram", tg)
                self.send("연결됐어요. 이제 여기서 자비스와 대화할 수 있어요.", chat_id=chat)
            return  # 짝 맞추기 전에는 아무에게도 답하지 않음
        if chat != self.chat_id:
            return
        threading.Thread(target=self._answer, args=(text,), daemon=True).start()

    def _answer(self, text: str) -> None:
        try:
            reply = self.handle(text)
        except Exception as e:
            reply = f"하다가 문제가 생겼어요: {e}"
        try:
            self.send(reply)
        except Exception as e:
            log.warning("텔레그램 답 보내기 실패: %s", e)

    def poll_once(self, timeout: int = 50) -> int:
        q = urllib.parse.urlencode({"offset": self.offset, "timeout": timeout,
                                    "allowed_updates": json.dumps(["message", "callback_query"])})
        with urllib.request.urlopen(self._url("getUpdates") + "?" + q, timeout=timeout + 15) as r:
            out = json.loads(r.read().decode("utf-8"))
        ups = out.get("result", [])
        for u in ups:
            self.offset = max(self.offset, u["update_id"] + 1)
            try:
                self._on_update(u)
            except Exception as e:
                log.warning("텔레그램 메시지 처리 실패: %s", e)
        return len(ups)

    def run(self, poll_timeout: int = 50) -> None:
        wait = 1.0
        while not self._stop.is_set():
            try:
                self.poll_once(poll_timeout)
                wait = 1.0
            except Exception as e:
                log.info("텔레그램 연결 문제, 다시 시도: %s", e)
                self._stop.wait(wait)
                wait = min(wait * 2, 60)

    def start(self, poll_timeout: int = 50) -> None:
        self.thread = threading.Thread(target=self.run, args=(poll_timeout,), daemon=True)
        self.thread.start()

    def stop(self) -> None:
        self._stop.set()
