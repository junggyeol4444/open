"""191묶음: 모양이 바뀐 묻는 말. 시험 도구 tests/tools/question_variant_sweep.py (156개 말, 고치기 전 36개를 그대로 했음).
'알람 끌까'는 '끌까'라는 알람을 맞췄고, '불 꺼줄 수 있나 모르겠네'는 불을 껐고, '방송 꺼도 돼?? 진짜'는 방송을 끄려 했음.
'메일 보내도 돼 ㅋㅋ'처럼 물음표 없는 '~도 돼'는 허락하는 말이라 원래대로 (메일은 보내기 전에 늘 물음)."""
from jarvis.mind.understand import rule_understand as r


def test_question_variants():
    for p in ("알람 끌까", "타이머 맞출까", "알람 끌까 말까", "메일 보낼까 말까 ㅠ", "방송 꺼도 돼?? 진짜", "불 꺼줄 수 있나 모르겠네", "타이머 맞추면 어떡해 ㅋㅋ"):
        assert r(p)["intent"] in ("notyet", "chat"), p
    assert r("날씨 궁금하네")["intent"] == "weather"
    assert r("5분 타이머 맞춰줘")["args"]["seconds"] == 300
    assert r("메모해 줘 우유 제발")["args"]["text"] == "우유 제발"
