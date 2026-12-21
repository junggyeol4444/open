"""유튜브 채널 구독자 수·최근 영상 조회수 (구글 문서 응답 모양, 가짜), 하루·한 주 정리 엮기."""
from datetime import date, timedelta

import pytest

from jarvis.app import Jarvis
from jarvis.remote.youtube import YouTubeStats


def fake_get(calls, hidden=False):
    def get(path, params, timeout=15.0):
        calls.append((path, dict(params)))
        if path == "channels":
            st = {"viewCount": "123456", "subscriberCount": "1230", "hiddenSubscriberCount": hidden, "videoCount": "42"}
            return {"items": [{"snippet": {"title": "독고필"}, "statistics": st,
                               "contentDetails": {"relatedPlaylists": {"uploads": "UUabc"}}}]}
        if path == "playlistItems":
            return {"items": [{"contentDetails": {"videoId": v}} for v in ("v1", "v2")]}
        if path == "videos":
            return {"items": [
                {"id": "v1", "snippet": {"title": "마크 서버 탐험 1화", "publishedAt": "2026-12-20T12:00:00Z", "liveBroadcastContent": "none"},
                 "statistics": {"viewCount": "1500", "likeCount": "80", "commentCount": "12"}},
                {"id": "v2", "snippet": {"title": "천마 등장", "publishedAt": "2026-12-21T12:00:00Z", "liveBroadcastContent": "none"},
                 "statistics": {"viewCount": "300", "commentCount": "3"}},
            ]}
        raise AssertionError(path)
    return get


def test_youtube_stats_requests_follow_docs():
    calls = []
    ys = YouTubeStats("KEY", "UCme", get=fake_get(calls))
    ch = ys.channel()
    assert ch == {"title": "독고필", "subs": 1230, "views": 123456, "videos": 42, "uploads": "UUabc"}
    vs = ys.recent_videos(5)
    assert [v["id"] for v in vs] == ["v2", "v1"] and vs[0]["likes"] is None and vs[1]["likes"] == 80
    pl = [c for c in calls if c[0] == "playlistItems"][0][1]
    assert pl["playlistId"] == "UUabc" and pl["maxResults"] == 5 and pl["key"] == "KEY"
    assert [c for c in calls if c[0] == "videos"][0][1]["id"] == "v1,v2"


@pytest.fixture
def j(cfg):
    jj = Jarvis(cfg, register_parts=False)
    yield jj
    jj.close()


def test_youtube_subs_and_videos_commands(j):
    calls = []
    j.thinker.youtube_stats_factory = lambda: YouTubeStats("KEY", "UCme", get=fake_get(calls))
    from jarvis.mind import followers as fl

    fl.record(j.cfg.data_dir, 1200, date.today() - timedelta(days=1), "youtube")
    out = j.handle("유튜브 구독자 몇 명이야")
    assert "구독자 1,230명" in out and "대략" in out and "어제보다 +30명" in out
    out = j.handle("최근 영상 조회수 알려줘")
    assert out.index("천마 등장") < out.index("마크 서버 탐험") and "조회 1,500, 좋아요 80, 댓글 12" in out


def test_hidden_subscriber_count(j):
    j.thinker.youtube_stats_factory = lambda: YouTubeStats("KEY", "UCme", get=fake_get([], hidden=True))
    assert "숨겨 두어서" in j.handle("유튜브 구독자 몇 명이야")


def test_youtube_in_daily_and_weekly(j):
    from jarvis.mind import followers as fl

    d = j.cfg.data_dir
    fl.record(d, 1000, date.today() - timedelta(days=7), "youtube")
    fl.record(d, 1100, date.today() - timedelta(days=1), "youtube")
    fl.record(d, 1110, date.today(), "youtube")
    assert "유튜브 구독자 1,110명 (어제보다 +10명" in j.handle("오늘 하루 정리해줘")
    assert "유튜브 구독자 1,110명 (일주일 전보다 +110명" in j.handle("이번 주 정리해줘")


def test_briefing_near_midnight_keeps_next_reminders(j):
    """밤 11시 52분에 10분 뒤(다음 날 0시 2분) 알림이 '오늘 어때?'에서 빠지던 것 (시험이 자정 근처에서만 실패해서 잡힘)."""
    from datetime import datetime

    from jarvis.mind import briefing

    now = datetime.now().replace(hour=23, minute=52, second=0, microsecond=0)
    j.memory.add_reminder(now.timestamp() + 600, "약 먹기")
    g = briefing.gather(j, now)
    assert [t for _, t in g["reminders"]] == ["약 먹기"]
    assert "내일 00:02 약 먹기" in briefing.compose(g)
