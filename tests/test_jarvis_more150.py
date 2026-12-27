"""150: '화면 밝기 50', '유튜브에서 재즈 틀어줘'(노래 없이도, '하이라이트'가 방송 표시로 안 감), 스포티파이·멜론은 짐작한 주소로 안 엶."""
from jarvis.mind.understand import rule_understand as r


def test_brightness_bare_number():
    assert r("화면 밝기 50")["args"] == {"op": "brightness", "value": 50}
    assert r("모니터 밝기 30 해줘")["args"] == {"op": "brightness", "value": 30}


def test_youtube_play_without_song_word():
    assert r("유튜브에서 재즈 틀어줘")["args"] == {"op": "play_search", "query": "재즈"}
    assert r("유튜브 로파이 틀어줘")["args"]["query"] == "로파이"
    assert r("유튜브에서 롤 하이라이트 틀어줘")["intent"] == "system"   # 방송 하이라이트 표시가 아님
    assert r("유튜브 좀 틀어줘")["args"].get("op") != "play_search"
    assert r("유튜브에서 재즈 틀지 마")["intent"] == "notyet"


def test_music_services_not_guessed():
    for t in ("스포티파이에서 재즈 틀어", "멜론에서 아이유 노래 틀어줘"):
        u = r(t)
        assert u["intent"] == "notyet" and "확인하지 못했어요" in u["args"]["say"], u
    assert r("멜론 켜줘")["args"] == {"op": "open_app", "target": "멜론"}


def test_next_days_range():
    from datetime import datetime

    from jarvis.mind.when import parse_when

    now = datetime(2026, 12, 27, 15, 0)   # 일요일: '이번 주'는 오늘 하루뿐
    for t, n in (("앞으로 일주일 일정", 7), ("일주일 일정", 7), ("7일 동안 일정", 7), ("3일 동안 일정", 3)):
        w = parse_when(t, now)
        assert w.range_start == now.date() and (w.range_end - w.range_start).days == n, (t, w)
    assert parse_when("일주일 뒤 일정", now).range_start is None   # 일주일 뒤 하루
    assert r("일정 다 보여줘")["args"]["text"] == "앞으로 일주일 일정"
