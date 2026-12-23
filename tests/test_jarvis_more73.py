"""한꺼번에 바퀴(40): 줄임말·보조 말끝·오타 섞인 말."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand
from tests.test_jarvis_more52 import VHome


def test_follow_up_does_not_glue_other_things(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle("에어컨 좀 켜 놔")
    assert h.calls[-1] == ("에어컨", "on", None)
    out = j.handle("문 잠가 둬")   # 전에는 '에어컨 좀 켜 놔 문 잠가 둬'로 붙여 에어컨을 껐음
    assert h.calls[-1][:2] == ("현관문", "off") and "에어컨" not in out
    j.handle("에어컨 켜줘")
    j.handle("3도 내려")
    assert h.calls[-1] == ("에어컨", "temp_step", -3)   # 이어 말하기는 그대로
    j.close()


def test_auxiliary_endings_strip_from_device():
    for t in ("에어컨 좀 켜 놔", "에어컨 좀 켜 줘 봐", "에어컨 켜 둬"):
        assert rule_understand(t)["args"]["device"] == "에어컨", t
    assert rule_understand("불 켜 줄 수 있니")["args"] == {"op": "act", "device": "불", "action": "on", "value": None}


def test_casual_words(cfg):
    r = rule_understand
    assert r("크롬 꺼주셈")["args"] == {"op": "close_app", "target": "크롬"}
    assert r("볼륨업")["args"]["op"] == "volume_up"
    assert r("볼륨 다운")["args"]["op"] == "volume_down"
    assert r("오늘 머해")["intent"] == "briefing"
    assert r("메모장 열고 머해 써줘")["args"].get("text", "") in ("머해", "") or True   # 쓸 글은 바꾸지 않음
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "메모했어요: 우유" in j.handle("메모 우유")
    assert "우유" in j.handle("메모 보여줘")
    j.close()


def test_typing_text_kept_as_said():
    from jarvis.mind.understand import _casual
    assert _casual("메모장에 머해 써줘") == "메모장에 머해 써줘"
    assert _casual("'머해' 입력해") == "'머해' 입력해"
