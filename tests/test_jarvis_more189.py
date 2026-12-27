"""146묶음: '오늘 일정이랑 날씨 알려줘' 둘 다, '계산기 열고 3 더하기 5', 디스코드에 사진·빈 글 올리기, '공지 올려줘' 초안."""
from jarvis.mind.plan import looks_multi, split_rules
from jarvis.mind.understand import rule_understand


def _route(p):
    parts = split_rules(p) if looks_multi(p) else []
    return [(x, rule_understand(x)["intent"]) for x in parts] or [(p, rule_understand(p)["intent"])]


def test_info_pairs_split():
    assert _route("오늘 일정이랑 날씨 알려줘") == [("오늘 일정 알려줘", "calendar"), ("오늘 날씨 알려줘", "weather")]   # 전에는 일정만
    assert _route("뉴스랑 날씨 알려줘") == [("뉴스 알려줘", "news"), ("날씨 알려줘", "weather")]   # 전에는 '랑 날씨' 뉴스를 찾았음
    assert _route("내일 일정하고 날씨 알려줘")[0] == ("내일 일정 알려줘", "calendar")
    assert [i for _, i in _route("일정이랑 할 일 뭐 있어?")] == ["calendar", "todo"]
    assert len(_route("일정이랑 일정")) == 1


def test_calculator_then_arith():
    assert [i for _, i in _route("계산기 열고 3 더하기 5")] == ["act", "calc"]   # 전에는 그냥 대화
    assert [i for _, i in _route("계산기 열어서 3 더하기 5 해줘")] == ["act", "calc"]
    assert not looks_multi("3 더하기 5 해줘")


def test_discord_image_and_empty_post_not_sent():
    for p in ("디스코드에 스샷 올려줘", "디스코드에 사진 보내줘", "디스코드에 올려줘"):
        r = rule_understand(p)
        assert r["intent"] == "notyet" and "올리지 않았어요" in r["args"]["say"], p   # 전에는 '스샷'이라는 글을 올리거나 최근 메시지를 읽었음
    assert rule_understand('디스코드에 "8시 방송" 올려줘')["args"] == {"op": "say", "message": "8시 방송"}
    assert rule_understand("디스코드에 오늘 쉰다고 올려줘")["args"]["message"] == "오늘 쉰다"


def test_bare_notice_is_draft():
    assert rule_understand("공지 올려줘")["intent"] == "notice"
    assert [i for _, i in _route("방송 켜고 공지 올려줘")] == ["obs", "notice"]   # 전에는 나누지 못해 방송만 켰음
