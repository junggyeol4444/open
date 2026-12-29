"""192묶음: 모양이 바뀐 남의 말·이미 한 일·짐작·할 생각. 시험 도구 tests/tools/talk_variant_sweep.py (136개 말, 고치기 전 27개를 그대로 했음).
'불 꺼 놨다고'·'컴퓨터 꺼 놨다고'는 불을 끄고 컴퓨터를 끄려 했고, '불 끄려나'는 불을 껐고, '엄마가 메일 보내래 ㅋㅋ'·'메일 보내야지 ㅋㅋ'는
메일을 보내려 했고, '알람 껐거든?'은 '껐거든'이라는 알람을 맞췄음."""
from jarvis.mind.understand import rule_understand as r


def test_talk_variants():
    for p in ("불 꺼 놨다고", "컴퓨터 꺼 놨다고", "불 끄려나", "메일 보내겠지?", "엄마가 메일 보내래 ㅋㅋ", "메일 보내야지 ㅋㅋ", "알람 껐거든?", "타이머 맞춰 놨어"):
        assert r(p)["intent"] in ("notyet", "chat"), p
    assert r("알람 몇 시에 맞췄어?")["args"]["op"] == "list"
    assert r("이제 자야지")["intent"] == "chat"
    assert r("메일 보내줘")["intent"] == "mail"
