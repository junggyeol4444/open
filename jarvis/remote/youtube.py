"""유튜브 라이브 채팅 받기 (YouTube Data API v3, 공개 라이브 채팅은 API 키로 읽을 수 있음).

- liveChatId: videos.list(part=liveStreamingDetails, id=영상) 의 liveStreamingDetails.activeLiveChatId
  영상 주소를 모르면 search.list(part=snippet, channelId, eventType=live, type=video) 로 지금 하는 라이브를 찾음
- 채팅: GET https://youtube.googleapis.com/youtube/v3/liveChat/messages (liveChatId, part=snippet,authorDetails, pageToken)
  응답 pollingIntervalMillis 만큼 기다렸다 다시, offlineAt 이 있으면 방송이 끝난 것
- 쿼터(구글 문서): liveChatMessages.list 한 번 5, videos.list 1, search.list 1(하루 100번 따로), 기본 하루 10,000
  -> 하루 쿼터를 넘지 않게 최소 15초 간격으로 묻는다 (15초면 시간당 1,200, 8시간 넘게 가능)
- 슈퍼챗: snippet.type == superChatEvent, snippet.superChatDetails.amountDisplayString, userComment
- 받은 채팅은 저장하지 않고 최근 500개만 메모리에 둔다.
"""

from __future__ import annotations

import json
import logging
import re
import threading
import time
import urllib.parse
import urllib.request
from collections import deque

log = logging.getLogger(__name__)

API = "https://youtube.googleapis.com/youtube/v3"
MIN_POLL = 15.0


def _get(path: str, params: dict, timeout: float = 15.0) -> dict:
    url = f"{API}/{path}?" + urllib.parse.urlencode(params, doseq=True)
    req = urllib.request.Request(url, headers={"User-Agent": "jarvis-open/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def video_id(text: str) -> str:
    m = re.search(r"(?:v=|youtu\.be/|/live/|/shorts/)([\w-]{11})", text or "")
    return m.group(1) if m else ""


class YouTubeChat:
    def __init__(self, key: str, channel_id: str = "", on_chat=None, on_superchat=None, get=None, sleep=None) -> None:
        self.key = key
        self.channel_id = channel_id
        self.on_chat = on_chat or (lambda c: None)
        self.on_superchat = on_superchat or (lambda s: None)
        self._get = get or _get
        self._sleep = sleep
        self.recent: deque = deque(maxlen=500)
        self.superchats: deque = deque(maxlen=300)
        self.chat_id = ""
        self.video = ""
        self.running = False
        self.last_error = ""
        self._stop = threading.Event()
        self.thread: threading.Thread | None = None

    def find_live_chat(self, video: str = "") -> str:
        vid = video_id(video) or video.strip()
        if not vid:
            if not self.channel_id:
                raise RuntimeError("어느 라이브인지 몰라요. 라이브 주소를 같이 말하거나 설정 [connect] youtube_channel_id 를 넣어 주세요.")
            s = self._get("search", {"part": "snippet", "channelId": self.channel_id, "eventType": "live", "type": "video", "key": self.key})
            items = s.get("items") or []
            if not items:
                raise RuntimeError("지금 하는 유튜브 라이브가 없어요.")
            vid = items[0]["id"]["videoId"]
        v = self._get("videos", {"part": "liveStreamingDetails", "id": vid, "key": self.key})
        items = v.get("items") or []
        chat = ((items[0].get("liveStreamingDetails") or {}).get("activeLiveChatId") if items else "") or ""
        if not chat:
            raise RuntimeError("그 영상은 지금 라이브 채팅이 없어요 (라이브가 아니거나 끝났어요).")
        self.video, self.chat_id = vid, chat
        return chat

    def poll_once(self, token: str = "") -> tuple[str, float, bool]:
        """(다음 pageToken, 기다릴 초, 방송 끝남)"""
        p = {"liveChatId": self.chat_id, "part": ["snippet", "authorDetails"], "key": self.key}
        if token:
            p["pageToken"] = token
        d = self._get("liveChat/messages", p)
        for it in d.get("items") or []:
            sn, au = it.get("snippet") or {}, it.get("authorDetails") or {}
            name = au.get("displayName", "")
            if sn.get("type") == "superChatEvent":
                sc = sn.get("superChatDetails") or {}
                s = {"nick": name, "amount": sc.get("amountDisplayString", ""), "text": sc.get("userComment", ""), "t": time.time()}
                self.superchats.append(s)
                self.on_superchat(s)
            elif sn.get("type") == "textMessageEvent" and sn.get("displayMessage"):
                c = {"nick": name, "text": sn["displayMessage"], "t": time.time()}
                self.recent.append(c)
                self.on_chat(c)
        wait = max(MIN_POLL, float(d.get("pollingIntervalMillis", 0)) / 1000)
        return d.get("nextPageToken", ""), wait, bool(d.get("offlineAt"))

    def _loop(self) -> None:
        token = ""
        self.running = True
        try:
            while not self._stop.is_set():
                try:
                    token, wait, offline = self.poll_once(token)
                except Exception as e:
                    self.last_error = str(e)
                    log.info("유튜브 채팅 실패: %s", e)
                    wait, offline = 60.0, False
                if offline:
                    self.last_error = "방송이 끝났어요"
                    break
                (self._sleep or self._stop.wait)(wait)
        finally:
            self.running = False

    def start(self, video: str = "") -> str:
        self.find_live_chat(video)
        if self.thread is None or not self.thread.is_alive():
            self._stop.clear()
            self.thread = threading.Thread(target=self._loop, daemon=True)
            self.thread.start()
        return self.video

    def stop(self) -> None:
        self._stop.set()


class YouTubeStats:
    """내 유튜브 채널 숫자 (공개 정보, API 키로 읽음). 구글 문서:
    - channels.list(part=statistics,contentDetails, id) -> statistics.subscriberCount(세 자리 유효숫자로 내림),
      hiddenSubscriberCount, viewCount, videoCount(공개 영상만), contentDetails.relatedPlaylists.uploads
    - playlistItems.list(part=contentDetails, playlistId=uploads, maxResults 0~50) -> contentDetails.videoId, videoPublishedAt
    - videos.list(part=snippet,statistics, id 50개까지) -> snippet.title, publishedAt, liveBroadcastContent,
      statistics.viewCount/likeCount/commentCount (숫자가 글자로 옴)"""

    def __init__(self, key: str, channel_id: str, get=None) -> None:
        if not channel_id:
            raise RuntimeError("유튜브 채널 ID 가 없어요. `연결.bat` 11번에서 넣어 주세요.")
        self.key, self.channel_id = key, channel_id
        self._get = get or _get

    def channel(self) -> dict:
        d = self._get("channels", {"part": "statistics,contentDetails,snippet", "id": self.channel_id, "key": self.key})
        items = d.get("items") or []
        if not items:
            raise RuntimeError("유튜브 채널을 못 찾았어요 (채널 ID 를 확인해 주세요)")
        it = items[0]
        st = it.get("statistics") or {}
        return {"title": (it.get("snippet") or {}).get("title", ""),
                "subs": None if st.get("hiddenSubscriberCount") else int(st.get("subscriberCount", 0)),
                "views": int(st.get("viewCount", 0)), "videos": int(st.get("videoCount", 0)),
                "uploads": ((it.get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads", "")}

    def recent_videos(self, n: int = 5) -> list[dict]:
        up = self.channel()["uploads"]
        if not up:
            return []
        d = self._get("playlistItems", {"part": "contentDetails", "playlistId": up, "maxResults": max(1, min(n, 50)), "key": self.key})
        ids = [(i.get("contentDetails") or {}).get("videoId") for i in d.get("items") or []]
        ids = [i for i in ids if i]
        if not ids:
            return []
        v = self._get("videos", {"part": "snippet,statistics", "id": ",".join(ids), "key": self.key})
        out = []
        for it in v.get("items") or []:
            sn, st = it.get("snippet") or {}, it.get("statistics") or {}
            out.append({"id": it.get("id", ""), "title": sn.get("title", ""), "published": sn.get("publishedAt", ""),
                        "live": sn.get("liveBroadcastContent", "none"),
                        "views": int(st.get("viewCount", 0)), "likes": int(st["likeCount"]) if "likeCount" in st else None,
                        "comments": int(st["commentCount"]) if "commentCount" in st else None})
        out.sort(key=lambda x: x["published"], reverse=True)
        return out
