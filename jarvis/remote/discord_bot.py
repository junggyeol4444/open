"""디스코드 새 메시지 알림 (디스코드 봇 계정, discord.py MIT).

디스코드는 개인 계정을 프로그램으로 움직이는 것(셀프봇)을 금지해서(디스코드 고객센터 '자동화된 사용자 계정'),
정결 님이 만든 '봇'을 정결 님 서버에 넣고, 그 봇이 볼 수 있는 메시지만 알린다.
- 알리는 것: 봇에게 온 DM, 정해 둔 채널(connect.discord_channels)의 새 메시지, 정결 님(connect.discord_user_id)을 부른 메시지
- 채널 글 내용을 읽으려면 개발자 포털 > Bot > 'Message Content Intent'를 켜야 한다
  (설치된 서버 사용자 1만 명 미만 봇은 직접 켤 수 있음 — 디스코드 개발자 문서).
- 받은 메시지는 기억에 저장하지 않고 최근 200개만 메모리에 둔다 (다른 사람 글).
"""

from __future__ import annotations

import asyncio
import logging
import threading
from collections import deque

log = logging.getLogger(__name__)


def should_notify(msg: dict, channels: list, user_id: str, bot_id: str) -> bool:
    """msg: {author_id, channel_id, is_dm, mentions:[id...]}"""
    if msg.get("author_id") in (bot_id, user_id):
        return False  # 내가(정결 님이) 쓴 글이나 봇 자신의 글은 알리지 않음
    if msg.get("is_dm"):
        return True
    if user_id and str(user_id) in [str(m) for m in msg.get("mentions", [])]:
        return True
    return str(msg.get("channel_id")) in [str(c) for c in channels]


def line(msg: dict) -> str:
    where = "DM" if msg.get("is_dm") else f"#{msg.get('channel', '')}"
    text = (msg.get("content") or "").strip() or "(글 없음 - 첨부나 Message Content Intent 꺼짐)"
    return f"💬 디스코드 {where} {msg.get('author', '')}: {text[:200]}"


class DiscordBridge:
    def __init__(self, token: str, channels: list, user_id: str = "", on_message=None) -> None:
        self.token = token
        self.channels = channels
        self.user_id = str(user_id or "")
        self.on_message = on_message or (lambda text: None)
        self.recent: deque = deque(maxlen=200)
        self.loop = None
        self.client = None
        self.thread: threading.Thread | None = None
        self.last_error = ""

    def handle(self, msg: dict, bot_id: str) -> bool:
        if not should_notify(msg, self.channels, self.user_id, bot_id):
            return False
        self.recent.append(msg)
        self.on_message(line(msg))
        return True

    def _run(self) -> None:
        import discord

        intents = discord.Intents.default()
        intents.message_content = True
        client = discord.Client(intents=intents)
        self.client = client

        @client.event
        async def on_message(m):
            msg = {"author_id": str(m.author.id), "author": m.author.display_name, "channel_id": str(m.channel.id),
                   "channel": getattr(m.channel, "name", "") or "", "is_dm": isinstance(m.channel, discord.DMChannel),
                   "mentions": [str(u.id) for u in m.mentions], "content": m.content}
            self.handle(msg, str(client.user.id) if client.user else "")

        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        try:
            self.loop.run_until_complete(client.start(self.token))
        except Exception as e:
            self.last_error = str(e)
            log.warning("디스코드 봇 연결 실패: %s", e)

    def start(self) -> None:
        if self.thread is None or not self.thread.is_alive():
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()

    def stop(self) -> None:
        if self.client is not None and self.loop is not None and self.loop.is_running():
            asyncio.run_coroutine_threadsafe(self.client.close(), self.loop)


API = "https://discord.com/api/v10"   # 디스코드 문서 API Reference: v10 Available


def send_message(token: str, channel_id: str, content: str, opener=None, timeout: float = 15.0) -> str:
    """봇으로 채널에 글 올리기 (디스코드 문서 Create Message: POST /channels/{channel.id}/messages, 2000자까지,
    봇은 Authorization: Bot 토큰, User-Agent: DiscordBot ($url, $versionNumber)).
    allowed_mentions.parse 를 비워서 @everyone·@here·역할·사람 부르기가 울리지 않게 함."""
    import json
    import urllib.request

    content = content.strip()
    if not content:
        raise ValueError("보낼 글이 비어 있어요")
    if len(content) > 2000:
        raise ValueError(f"디스코드 글은 2000자까지예요 (지금 {len(content)}자)")
    if not str(channel_id).isdigit():
        raise ValueError("디스코드 채널 ID 는 숫자예요 (디스코드 개발자 모드에서 채널 오른쪽 클릭 > ID 복사)")
    body = json.dumps({"content": content, "allowed_mentions": {"parse": []}}).encode("utf-8")
    req = urllib.request.Request(f"{API}/channels/{channel_id}/messages", data=body, method="POST", headers={
        "Authorization": f"Bot {token}", "Content-Type": "application/json",
        "User-Agent": "DiscordBot (https://github.com/junggyeol4444/open, 0.1)"})
    with (opener or urllib.request.urlopen)(req, timeout=timeout) as r:
        return str(json.loads(r.read().decode("utf-8")).get("id", ""))
