"""172묶음: 남이 한 말을 옮기는 말은 하지 않음. 시험 도구 tests/tools/hearsay_sweep.py (392개 말).
'엄마가 불 끄래'는 불을 끄고 '팀장님이 메일 보내라고 했어'는 메일을 보내려 했음 (보내기 전에 묻기는 했음).
'엄마한테 불 끄라고 해줘'는 '엄마한테 불 끄라고'라는 기기를 끄려 했음."""
from jarvis.mind.understand import rule_understand as r


def test_hearsay_does_not_act():
    for p in ("엄마가 불 끄래", "팀장님이 메일 보내라고 했어", "형이 크롬 닫으래", "시청자가 방송 꺼 달래", "동생이 현관문 열어 달라고 했어"):
        assert r(p)["intent"] == "notyet", p
    for p in ("내일 비가 온대", "엄마가 생일이래", "엄마가 밥 먹으래"):
        assert r(p)["intent"] != "notyet", p   # 하는 일이 아닌 말은 대화


def test_relay_not_supported():
    assert r("엄마한테 불 끄라고 해줘")["intent"] == "notyet"
    assert r("김팀장한테 늦는다고 메일 보내줘")["intent"] == "mail"
