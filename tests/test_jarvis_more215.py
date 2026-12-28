"""173묶음: 내가 할 생각을 말하는 말은 하지 않음. 시험 도구 tests/tools/plan_talk_sweep.py (144개 말, 고치기 전 57개가 무언가를 했음).
'불 끄려고'는 불을 끄고, '녹화 시작할 거야'는 녹화를 시작하고, '방송 켜려고 하는데 준비 됐어?'는 방송을 켜려 했음 (이제 방송 점검)."""
from jarvis.mind.understand import rule_understand as r


def test_plan_talk_does_not_act():
    for p in ("불 끄려고", "녹화 시작할 거야", "메일 보내려고 해", "방송 켤 예정이야", "알람 끌 거야", "불 끌 거야?"):
        assert r(p)["intent"] == "notyet", p
    assert r("방송 켜려고 하는데 준비 됐어?")["intent"] == "stream_prep"
    assert r("불 꺼 줄 거야?")["args"]["action"] == "off"   # 해 달라는 말은 함
    assert r("나 이제 잘 거야")["intent"] == "chat"
