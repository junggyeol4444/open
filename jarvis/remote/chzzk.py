"""치지직 방송 채팅 받기 (치지직 공식 Open API, https://chzzk.gitbook.io/chzzk).

- 인증: 치지직 개발자 센터에 애플리케이션을 등록해 Client ID·Secret 과 로그인 리디렉션 URL 을 받는다.
  정결 님이 브라우저에서 https://chzzk.naver.com/account-interlock?clientId=..&redirectUri=..&state=.. 로 허락하면
  code 가 리디렉션 URL 로 오고, POST /auth/v1/token 으로 accessToken(1일)·refreshToken(30일, 한 번만 씀)을 받는다.
- 세션: GET https://openapi.chzzk.naver.com/open/v1/sessions/auth (Authorization: Bearer) -> content.url
  (예: https://ssio08.nchat.naver.com:443?auth=TOKEN). 문서: socket.io-client 1.0.0~2.0.3, transports websocket.
  -> 웹소켓 wss://호스트/socket.io/?auth=..&EIO=3&transport=websocket 으로 붙는다 (Engine.IO 3).
- SYSTEM 이벤트 type=connected 의 data.sessionKey 로 POST /open/v1/sessions/events/subscribe/chat?sessionKey=.. (채팅 조회 권한)
- CHAT 이벤트: channelId, senderChannelId, profile.nickname, content, emojis, messageTime(ms)
- 후원: POST /open/v1/sessions/events/subscribe/donation?sessionKey=.. (후원 조회 권한).
  DONATION 이벤트: donationType(CHAT|VIDEO), donatorNickname, payAmount(글, 원), donationText
- 받은 채팅은 기억에 저장하지 않고(다른 사람 글) 최근 500개만 메모리에 둔다. 후원은 오늘 고마움을 전할 수 있게 최근 300개.
"""

from __future__ import annotations

import json
import logging
import re
import threading
import time
import urllib.parse
import urllib.request
from collections import Counter, deque

log = logging.getLogger(__name__)

API = "https://openapi.chzzk.naver.com"
INTERLOCK = "https://chzzk.naver.com/account-interlock"


def _req(method: str, path: str, body: dict | None = None, token: str = "", timeout: float = 15.0, opener=None) -> dict:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json", "User-Agent": "jarvis-open/0.1"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(API + path, data=data, headers=headers, method=method)
    with (opener or urllib.request.urlopen)(req, timeout=timeout) as r:
        d = json.loads(r.read().decode("utf-8"))
    if d.get("code") not in (200, None):
        raise RuntimeError(f"치지직 API 오류 {d.get('code')}: {d.get('message')}")
    return d.get("content") or {}


def _client_req(path: str, client_id: str, client_secret: str, timeout: float = 15.0, opener=None) -> dict:
    """Client 인증 API (공식 문서 tips#client-api: Client-Id, Client-Secret 헤더). 예: 카테고리 검색."""
    headers = {"Client-Id": client_id, "Client-Secret": client_secret, "Content-Type": "application/json",
               "User-Agent": "jarvis-open/0.1"}
    req = urllib.request.Request(API + path, headers=headers, method="GET")
    with (opener or urllib.request.urlopen)(req, timeout=timeout) as r:
        d = json.loads(r.read().decode("utf-8"))
    if d.get("code") not in (200, None):
        raise RuntimeError(f"치지직 API 오류 {d.get('code')}: {d.get('message')}")
    return d.get("content") or {}


class LiveSetting:
    """방송 설정 (공식 문서 Live: GET/PATCH /open/v1/lives/setting, '방송 설정 조회'·'방송 설정 변경' 권한).
    PATCH 는 바꿀 값만 보냄: defaultLiveTitle(빈 값 불가), categoryType(GAME|SPORTS|ETC)+categoryId, tags(공백·특수문자 불가).
    카테고리 검색: GET /open/v1/categories/search?query=..&size=.. (Client 인증)."""

    def __init__(self, auth: "ChzzkAuth", request=None, client_request=None) -> None:
        self.auth = auth
        self._request = request
        self._client_request = client_request

    def get(self) -> dict:
        return (self._request or _req)("GET", "/open/v1/lives/setting", token=self.auth.token())

    def patch(self, **fields) -> None:
        body = {k: v for k, v in fields.items() if v is not None}
        if "defaultLiveTitle" in body and not str(body["defaultLiveTitle"]).strip():
            raise ValueError("방송 제목은 비워 둘 수 없어요")
        if "tags" in body:
            bad = [t for t in body["tags"] if re.search(r"[^0-9A-Za-z가-힣ㄱ-ㅎㅏ-ㅣ]", t)]
            if bad:
                raise ValueError("태그에는 띄어쓰기·특수문자를 쓸 수 없어요: " + ", ".join(bad))
        (self._request or _req)("PATCH", "/open/v1/lives/setting", body, token=self.auth.token())

    def search_category(self, query: str, size: int = 10) -> list[dict]:
        app = self.auth.store.get_json("chzzk:app") or {}
        if not app.get("client_id"):
            raise RuntimeError("치지직 앱 정보가 없어요. `연결.bat` > 치지직에서 연결해 주세요.")
        q = urllib.parse.urlencode({"query": query, "size": max(1, min(size, 50))})
        c = (self._client_request or _client_req)(f"/open/v1/categories/search?{q}", app["client_id"], app["client_secret"])
        return list(c.get("data") or [])


class ChatOps:
    """채팅 보내기·공지·설정 (공식 문서 Chat). 권한: '채팅 메시지 쓰기', '채팅 공지 쓰기', '채팅 설정 조회'·'채팅 설정 변경'.
    - POST /open/v1/chats/send {message(100자까지)} -> messageId
    - POST /open/v1/chats/notice {message(100자까지) 또는 messageId}
    - GET/PUT /open/v1/chats/settings: chatAvailableCondition(NONE|REAL_NAME), chatAvailableGroup(ALL|FOLLOWER|MANAGER|SUBSCRIBER),
      minFollowerMinute, allowSubscriberInFollowerMode, chatSlowModeSec, chatEmojiMode
    PUT 은 지금 설정을 읽어 바꿀 값만 덮어쓴 뒤 전부 보냄 (문서에 '일부만 보내도 된다'는 말이 없어서)."""
    MAX = 100
    SLOW = (0, 3, 5, 10, 30, 60, 120, 300)
    FOLLOW_MIN = (0, 5, 10, 30, 60, 1440, 10080, 43200, 86400, 129600, 172800, 216000, 259200)
    KEYS = ("chatAvailableCondition", "chatAvailableGroup", "minFollowerMinute", "allowSubscriberInFollowerMode",
            "chatSlowModeSec", "chatEmojiMode")

    def __init__(self, auth: "ChzzkAuth", request=None) -> None:
        self.auth = auth
        self._request = request

    def _r(self, *a, **kw):
        return (self._request or _req)(*a, token=self.auth.token(), **kw)

    def _check(self, message: str) -> str:
        m = message.strip()
        if not m:
            raise ValueError("보낼 글이 비어 있어요")
        if len(m) > self.MAX:
            raise ValueError(f"치지직 채팅은 {self.MAX}자까지예요 (지금 {len(m)}자)")
        return m

    def send(self, message: str) -> str:
        return str(self._r("POST", "/open/v1/chats/send", {"message": self._check(message)}).get("messageId", ""))

    def notice(self, message: str) -> None:
        self._r("POST", "/open/v1/chats/notice", {"message": self._check(message)})

    def settings(self) -> dict:
        return self._r("GET", "/open/v1/chats/settings")

    def blind(self, chat_channel_id: str, message_time: int, sender_channel_id: str) -> None:
        """채팅 가리기: POST /open/v1/chats/blind-message (권한 '채팅 메시지 쓰기'). 400 스트리머 아님, 403 권한 없음, 404 없는 채팅."""
        if not (chat_channel_id and message_time and sender_channel_id):
            raise ValueError("그 채팅은 가리는 데 필요한 정보(채널·보낸 사람·시각)가 없어요")
        self._r("POST", "/open/v1/chats/blind-message", {"chatChannelId": chat_channel_id, "messageTime": int(message_time),
                                                         "senderChannelId": sender_channel_id})

    def update(self, **changes) -> dict:
        if "chatSlowModeSec" in changes and changes["chatSlowModeSec"] not in self.SLOW:
            raise ValueError("슬로우 모드는 " + ", ".join(f"{x}초" for x in self.SLOW[1:]) + " 중에서만 돼요")
        if "minFollowerMinute" in changes and changes["minFollowerMinute"] not in self.FOLLOW_MIN:
            raise ValueError("팔로우 시간 조건은 0·5·10·30·60분, 1·7·30·60·90·120·150·180일 중에서만 돼요")
        body = {k: v for k, v in self.settings().items() if k in self.KEYS}
        body.update(changes)
        self._r("PUT", "/open/v1/chats/settings", body)
        return body


class ChannelInfo:
    """내 채널 정보 (공식 문서 User·Channel).
    - GET /open/v1/users/me (권한 '유저 정보 조회') -> channelId, channelName
    - GET /open/v1/channels?channelIds=.. (Client 인증, 20개까지) -> channelName, followerCount, verifiedMark
    - GET /open/v1/channels/followers?page=&size=(1~50) (권한 '채널 팔로워 조회') -> channelId, channelName, createdDate
    - GET /open/v1/channels/subscribers?page=&size=&sort=RECENT|LONGER (권한 '채널 구독자 조회') -> channelName, month, tierNo, createdDate"""

    def __init__(self, auth: "ChzzkAuth", request=None, client_request=None) -> None:
        self.auth = auth
        self._request = request
        self._client_request = client_request

    def _r(self, path: str) -> dict:
        return (self._request or _req)("GET", path, token=self.auth.token())

    def me(self) -> dict:
        return self._r("/open/v1/users/me")

    def channel(self, channel_id: str) -> dict:
        app = self.auth.store.get_json("chzzk:app") or {}
        q = urllib.parse.urlencode({"channelIds": channel_id})
        c = (self._client_request or _client_req)(f"/open/v1/channels?{q}", app.get("client_id", ""), app.get("client_secret", ""))
        data = c.get("data") or []
        return data[0] if data else {}

    def _pages(self, path: str, extra: dict | None = None, max_pages: int = 4) -> tuple[list[dict], bool]:
        out = []
        for page in range(max_pages):
            q = urllib.parse.urlencode({"page": page, "size": 50, **(extra or {})})
            data = list(self._r(f"{path}?{q}").get("data") or [])
            out += data
            if len(data) < 50:
                return out, False
        return out, True

    def followers(self, max_pages: int = 4) -> tuple[list[dict], bool]:
        return self._pages("/open/v1/channels/followers", None, max_pages)

    def subscribers(self, max_pages: int = 20) -> tuple[list[dict], bool]:
        return self._pages("/open/v1/channels/subscribers", {"sort": "RECENT"}, max_pages)


def settings_text(st: dict) -> str:
    grp = {"ALL": "누구나", "FOLLOWER": "팔로워만", "MANAGER": "매니저만", "SUBSCRIBER": "구독자만"}.get(st.get("chatAvailableGroup"), st.get("chatAvailableGroup"))
    parts = [f"채팅 가능: {grp}"]
    if st.get("chatAvailableGroup") == "FOLLOWER" and st.get("minFollowerMinute"):
        m = int(st["minFollowerMinute"])
        parts.append(f"팔로우 {m // 1440}일 이상" if m >= 1440 else f"팔로우 {m}분 이상")
    if st.get("chatAvailableCondition") == "REAL_NAME":
        parts.append("본인 인증한 사람만")
    sl = int(st.get("chatSlowModeSec") or 0)
    parts.append(f"슬로우 모드 {sl}초" if sl else "슬로우 모드 꺼짐")
    if st.get("chatEmojiMode"):
        parts.append("이모티콘만")
    return ", ".join(parts)


class ChzzkAuth:
    """토큰을 SecretStore 에 두고, 만료되면 refreshToken 으로 새로 받는다 (새 refreshToken 도 저장)."""

    def __init__(self, store, request=None) -> None:
        self.store = store
        self._request = request

    def request(self, *a, **kw):
        return (self._request or _req)(*a, **kw)  # 시험에서 바꿔 끼울 수 있게 부를 때 찾음

    def login_url(self, client_id: str, redirect_uri: str, state: str) -> str:
        q = urllib.parse.urlencode({"clientId": client_id, "redirectUri": redirect_uri, "state": state})
        return f"{INTERLOCK}?{q}"

    def exchange(self, code: str, state: str) -> None:
        app = self.store.get_json("chzzk:app") or {}
        c = self.request("POST", "/auth/v1/token", {"grantType": "authorization_code", "clientId": app["client_id"],
                                                     "clientSecret": app["client_secret"], "code": code, "state": state})
        self._save(c)

    def _save(self, c: dict) -> None:
        self.store.set_json("chzzk:token", {"access": c["accessToken"], "refresh": c["refreshToken"],
                                            "expires": time.time() + float(c.get("expiresIn", 86400)) - 300})

    def token(self) -> str:
        t = self.store.get_json("chzzk:token") or {}
        if not t:
            raise RuntimeError("치지직이 연결되어 있지 않아요. `연결.bat` > 치지직에서 연결해 주세요.")
        if time.time() < t.get("expires", 0):
            return t["access"]
        app = self.store.get_json("chzzk:app") or {}
        c = self.request("POST", "/auth/v1/token", {"grantType": "refresh_token", "refreshToken": t["refresh"],
                                                     "clientId": app["client_id"], "clientSecret": app["client_secret"]})
        self._save(c)
        return c["accessToken"]


def ws_url(session_url: str) -> str:
    """https://ssio08.nchat.naver.com:443?auth=TOKEN -> wss://ssio08.nchat.naver.com:443/socket.io/?auth=TOKEN&EIO=3&transport=websocket"""
    u = urllib.parse.urlparse(session_url)
    q = urllib.parse.parse_qs(u.query)
    q.update({"EIO": ["3"], "transport": ["websocket"]})
    scheme = "wss" if u.scheme in ("https", "wss") else "ws"
    path = u.path if u.path and u.path != "/" else "/socket.io/"
    return urllib.parse.urlunparse((scheme, u.netloc, path, "", urllib.parse.urlencode(q, doseq=True), ""))


def parse_packet(raw: str):
    """Engine.IO 3 / Socket.IO 2 글 묶음 하나. ('open', dict) | ('ping'|'pong', None) | ('event', 이름, 데이터) | ('other', raw)"""
    if not raw:
        return ("other", raw)
    t = raw[0]
    if t == "0":
        return ("open", json.loads(raw[1:] or "{}"))
    if t == "2":
        return ("ping", None)
    if t == "3":
        return ("pong", None)
    if raw.startswith("42"):
        arr = json.loads(raw[2:])
        name, data = arr[0], (arr[1] if len(arr) > 1 else None)
        if isinstance(data, str):  # 치지직은 JSON 을 글로 한 번 더 감싸서 보냄
            try:
                data = json.loads(data)
            except ValueError:
                pass
        return ("event", name, data)
    return ("other", raw)


_Q = re.compile(r"(\?|뭐|언제|어디|왜|어떻게|몇|누구|되나요|인가요|나요|까요|해요\?|있어요\?)")


def faq(messages: list[str], top: int = 5) -> list[tuple[str, int]]:
    """질문처럼 보이는 채팅을 비슷한 것끼리 묶어 많이 나온 순서로 (글자 모양 겹침)."""
    qs = [m.strip() for m in messages if _Q.search(m) and len(m.strip()) >= 3]
    norm = lambda s: re.sub(r"[\s?!.~ㅋㅎㅠㅜ]+", "", s.lower())
    groups: list[list[str]] = []
    for q in qs:
        n = norm(q)
        for g in groups:
            m = norm(g[0])
            a, b = set(n[i:i + 2] for i in range(len(n) - 1)), set(m[i:i + 2] for i in range(len(m) - 1))
            if a and b and len(a & b) / len(a | b) >= 0.5:
                g.append(q)
                break
        else:
            groups.append([q])
    groups.sort(key=len, reverse=True)
    return [(Counter(g).most_common(1)[0][0], len(g)) for g in groups[:top] if len(g) >= 2] or \
           [(g[0], len(g)) for g in groups[:top]]


class ChzzkChat:
    def __init__(self, auth: ChzzkAuth, on_chat=None, request=None, connect=None, on_donation=None, on_subscription=None) -> None:
        self.auth = auth
        self._request = request
        self.on_chat = on_chat or (lambda c: None)
        self.on_donation = on_donation or (lambda d: None)
        self.donations: deque = deque(maxlen=300)
        self.donation_ok = None  # 후원 구독이 되었는지 (권한이 없으면 False)
        self.on_subscription = on_subscription or (lambda d: None)
        self.subs: deque = deque(maxlen=300)
        self.subscription_ok = None  # 구독 이벤트 구독이 되었는지 (앱에 '구독 조회' 권한이 없으면 False)
        self._connect = connect
        self.recent: deque = deque(maxlen=500)
        self._stop = threading.Event()
        self.thread: threading.Thread | None = None
        self.connected = False
        self.last_error = ""

    def request(self, *a, **kw):
        return (self._request or _req)(*a, **kw)

    def _open(self):
        url = self.request("GET", "/open/v1/sessions/auth", token=self.auth.token())["url"]
        target = ws_url(url)
        if self._connect is not None:
            return self._connect(target)
        import websocket

        return websocket.create_connection(target, timeout=30)

    def run_once(self) -> None:
        ws = self._open()
        ping_every, last_ping = 25.0, time.time()
        try:
            while not self._stop.is_set():
                if time.time() - last_ping >= ping_every:
                    ws.send("2")  # Engine.IO 3: 클라이언트가 ping
                    last_ping = time.time()
                try:
                    raw = ws.recv()
                except Exception as e:
                    if "timed out" in str(e).lower():
                        continue
                    raise
                if raw is None or raw == "":
                    break
                p = parse_packet(raw)
                if p[0] == "open":
                    ping_every = max(5.0, float(p[1].get("pingInterval", 25000)) / 1000 - 2)
                elif p[0] == "event":
                    self._event(p[1], p[2])
        finally:
            self.connected = False
            try:
                ws.close()
            except Exception:
                pass

    def _event(self, name: str, data) -> None:
        if name == "SYSTEM" and isinstance(data, dict):
            if data.get("type") == "connected":
                key = (data.get("data") or {}).get("sessionKey", "")
                q = urllib.parse.urlencode({"sessionKey": key})
                self.request("POST", "/open/v1/sessions/events/subscribe/chat?" + q, body={}, token=self.auth.token())
                try:  # 후원 조회 권한이 없는 앱이면 실패 -> 채팅만 받음
                    self.request("POST", "/open/v1/sessions/events/subscribe/donation?" + q, body={}, token=self.auth.token())
                    self.donation_ok = True
                except Exception as e:
                    self.donation_ok = False
                    log.info("치지직 후원 구독 실패 (앱에 '후원 조회' 권한 필요): %s", e)
                try:  # 공식 문서: POST /open/v1/sessions/events/subscribe/subscription ('구독 조회' 권한)
                    self.request("POST", "/open/v1/sessions/events/subscribe/subscription?" + q, body={}, token=self.auth.token())
                    self.subscription_ok = True
                except Exception as e:
                    self.subscription_ok = False
                    log.info("치지직 구독 이벤트 구독 실패 (앱에 '구독 조회' 권한 필요): %s", e)
            elif data.get("type") == "subscribed":
                self.connected = True
        elif name == "DONATION" and isinstance(data, dict):
            try:
                amount = int(str(data.get("payAmount", "0")).replace(",", "") or 0)
            except ValueError:
                amount = 0
            d = {"nick": data.get("donatorNickname", "") or "익명", "amount": amount, "text": data.get("donationText", ""),
                 "kind": data.get("donationType", "CHAT"), "t": time.time()}
            self.donations.append(d)
            self.on_donation(d)
        elif name == "SUBSCRIPTION" and isinstance(data, dict):
            # 공식 문서 필드: subscriberChannelId, subscriberNickname, tierNo(1|2), tierName, month
            # (month 설명은 문서 글이 깨져 있어 정확한 뜻을 확인 못 해서 알림에는 쓰지 않음)
            d = {"nick": data.get("subscriberNickname", "") or "익명", "tier": int(data.get("tierNo") or 1),
                 "tier_name": data.get("tierName", ""), "month": data.get("month"), "t": time.time()}
            self.subs.append(d)
            self.on_subscription(d)
        elif name == "CHAT" and isinstance(data, dict):
            c = {"nick": (data.get("profile") or {}).get("nickname", ""), "text": data.get("content", ""),
                 "t": (data.get("messageTime") or time.time() * 1000) / 1000,
                 # 채팅 가리기(blind-message)에 필요한 값 (공식 문서: chatChannelId, messageTime, senderChannelId)
                 "chan": data.get("channelId", ""), "sender": data.get("senderChannelId", ""), "ms": data.get("messageTime")}
            self.recent.append(c)
            self.on_chat(c)

    def _loop(self) -> None:
        wait = 5
        while not self._stop.is_set():
            try:
                self.run_once()
                wait = 5
            except Exception as e:
                self.last_error = str(e)
                log.info("치지직 채팅 연결 끊김: %s", e)
            self._stop.wait(wait)
            wait = min(wait * 2, 300)

    def start(self) -> None:
        if self.thread is None or not self.thread.is_alive():
            self._stop.clear()
            self.thread = threading.Thread(target=self._loop, daemon=True)
            self.thread.start()

    def stop(self) -> None:
        self._stop.set()


def subscription_line(d: dict) -> str:
    return f"⭐ {d['nick']}님 구독" + (f" ({d['tier_name']})" if d.get("tier_name") else f" (티어 {d.get('tier', 1)})")


def donation_line(d: dict) -> str:
    kind = "영상 후원" if d.get("kind") == "VIDEO" else "후원"
    return f"💰 {d['nick']}님 {d['amount']:,}원 {kind}" + (f": {d['text'][:100]}" if d.get("text") else "")
