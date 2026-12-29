"""223묶음: '계좌 잔액'·'카드 결제 내역'·'이번 달 얼마 썼어'는 은행·카드 정보를 보지 않는다고 말함 (전에는 대화). '카드 결제 내역 메일 찾아'는 메일 찾기 그대로."""
from jarvis.mind.understand import rule_understand as r


def test_bank_words():
    for p in ("계좌 잔액", "카드 결제 내역", "이번 달 얼마 썼어", "통장 잔고 알려줘"):
        assert r(p)["intent"] == "notyet", p
    assert r("카드 결제 내역 메일 찾아")["intent"] == "mail"
    assert r("송금해 엄마한테 5만원")["intent"] == "notyet"
