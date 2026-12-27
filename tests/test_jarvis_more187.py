"""187: '메모해줘 우유 사기 그리고 타이머 5분'은 메모 내용에 '해줘'를 붙이지 않음, '5분 타이머 맞추고 메모해줘 라면'은 둘로 나눔, '할 일 보여주고 메모도 보여줘'도 둘 다, '우유 사라고 메모해줘'·'전화하라고 메모해줘'는 '우유 사라'·'전화하라' (전에는 '우유 사')."""
from jarvis.app import Jarvis
from jarvis.mind.plan import split_rules
from jarvis.mind.understand import rule_understand as r


def test_mixed_chains_and_memo(cfg):
    assert split_rules("메모해줘 우유 사기 그리고 타이머 5분")[0] == "메모해줘 우유 사기"
    assert split_rules("5분 타이머 맞추고 메모해줘 라면") == ["5분 타이머 맞춰줘", "메모해줘 라면"]
    assert len(split_rules("할 일 보여주고 메모도 보여줘")) == 2
    assert r("메모도 보여줘")["intent"] == "memo"
    assert r("우유 사라고 메모해줘")["args"]["text"] == "우유 사라"
    assert r("전화하라고 메모해줘")["args"]["text"] == "전화하라"
    assert r("내일은 휴가라고 메모해줘")["args"]["text"] == "내일은 휴가"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "메모했어요: 라면" in j.handle("5분 타이머 맞추고 메모해줘 라면")
    j.close()
