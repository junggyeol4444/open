"""치지직 구독 알림, 팔로워 수 날짜별 기록과 방송 요약·하루 정리·한 주 정리 엮기."""
import json
from datetime import date, datetime, timedelta

import pytest

from jarvis.app import Jarvis


def test_subscription_event_and_subscribe_call():
    from jarvis.remote.chzzk import ChzzkChat, subscription_line

    calls, got = [], []

    class A:
        def token(self):
            return "tok"

    c = ChzzkChat(A(), request=lambda *a, **k: calls.append(a[1]) or {}, on_subscription=got.append)
    c._event("SYSTEM", {"type": "connected", "data": {"sessionKey": "K"}})
    assert any(p.startswith("/open/v1/sessions/events/subscribe/subscription?sessionKey=K") for p in calls)
    assert c.subscription_ok is True
    c._event("SUBSCRIPTION", {"channelId": "CH", "subscriberChannelId": "S", "subscriberNickname": "천마팬",
                              "tierNo": 2, "tierName": "골드", "month": 3})
    assert got and got[0]["nick"] == "천마팬" and got[0]["tier"] == 2
    assert subscription_line(got[0]) == "⭐ 천마팬님 구독 (골드)"


def test_follower_history_change(tmp_path):
    from jarvis.mind import followers as fl

    today = date(2026, 12, 22)
    fl.record(tmp_path, 1000, today - timedelta(days=9))
    fl.record(tmp_path, 1100, today - timedelta(days=2))
    assert fl.change(tmp_path, 1, today) is None          # 오늘 숫자가 없음
    fl.record(tmp_path, 1150, today)
    assert fl.change(tmp_path, 1, today) == (1150, 50)    # 어제가 없으면 그 앞 가장 가까운 날(2일 전)
    assert fl.change(tmp_path, 7, today) == (1150, 150)


def test_daily_followers_once_a_day(cfg):
    from jarvis.mind import followers as fl

    j = Jarvis(cfg, register_parts=False)
    n = [0]

    def fetch(app):
        n[0] += 1
        return 500

    d = fl.DailyFollowers(j, fetch=fetch)
    assert d.tick(date(2026, 12, 22)) == 500 and d.tick(date(2026, 12, 22)) is None and n[0] == 1
    assert fl.history(j.cfg.data_dir) == {"2026-12-22": 500}
    j.close()


def test_stream_report_includes_subs_and_followers(cfg):
    from jarvis.mind.streamreport import report_text, stream_numbers

    j = Jarvis(cfg, register_parts=False)
    now = datetime.now().timestamp()

    class C:
        recent, donations = [], []
        subs = [{"nick": "a", "t": now - 10}, {"nick": "b", "t": now - 5}]

    j.chzzk = C()
    n = stream_numbers(j, now - 3600, now)
    n["followers_gain"], n["followers"] = 12, 1234
    out = report_text(n)
    assert "새 구독: 2번" in out and "방송 중 +12명 (지금 1,234명)" in out
    j.close()


def test_evening_and_weekly_show_followers(cfg):
    from jarvis.mind import followers as fl

    j = Jarvis(cfg, register_parts=False)
    today = date.today()
    fl.record(j.cfg.data_dir, 900, today - timedelta(days=7))
    fl.record(j.cfg.data_dir, 950, today - timedelta(days=1))
    fl.record(j.cfg.data_dir, 960, today)
    assert "치지직 팔로워 960명 (어제보다 +10명)" in j.handle("오늘 하루 정리해줘")
    assert "치지직 팔로워 960명 (일주일 전보다 +60명)" in j.handle("이번 주 정리해줘")
    j.close()
