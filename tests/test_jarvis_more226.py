"""184묶음: 집 기기·글 입력 말. '커튼 쳐줘'·'블라인드 내려'는 닫기, '커튼 걷어줘'는 열기 (전에는 못 알아들었음).
'청소기 충전기로 보내'·'청소기 복귀'는 멈추고 충전기로 (홈어시스턴트 vacuum.return_to_base). '티비 채널 올려'는 하지 않음
(전에는 '티비 채널'이라는 기기를 켜려 했음). '안녕이라고 쳐줘'·'안녕 타이핑해줘'·'메모장에 안녕 쳐줘'는 글 입력 (전에는 그냥 대화)."""
from jarvis.mind.understand import rule_understand as r


def test_cover_and_vacuum():
    assert r("커튼 쳐줘")["args"] == {"op": "act", "device": "커튼", "action": "off", "value": None}
    assert r("거실 커튼 쳐")["args"]["device"] == "거실 커튼"
    assert r("블라인드 내려")["args"]["action"] == "off"
    assert r("커튼 걷어줘")["args"]["action"] == "on"
    assert r("청소기 충전기로 보내")["args"] == {"op": "act", "device": "청소기", "action": "off", "value": None}
    assert r("커튼 쳤어")["intent"] != "home"   # 한 일을 알리는 말


def test_tv_channel_not_done():
    x = r("티비 채널 올려")
    assert x["intent"] == "notyet" and "아무것도 바꾸지 않았어요" in x["args"]["say"]


def test_typing_words():
    assert r("안녕이라고 쳐줘")["args"] == {"op": "type", "text": "안녕"}
    assert r("안녕 타이핑해줘")["args"] == {"op": "type", "text": "안녕"}
    assert r("메모장에 안녕 쳐줘")["args"] == {"op": "open_type", "target": "메모장", "text": "안녕"}
    for p in ("박수 쳐줘", "밑줄 쳐줘"):
        assert r(p)["intent"] != "act", p
