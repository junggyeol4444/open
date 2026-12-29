"""278묶음: '프린터 연결'·'에어팟 연결'·'마우스 감도'·'키보드 언어 바꿔'는 윈도우 설정 화면 (Microsoft 문서 표의 ms-settings 주소, 전에는 대화),
'캡스락 꺼'·'숫자 키 켜'는 못 한다고 말함 (전에는 '캡스락' 앱을 닫거나 '숫자 키' 앱을 열려 했음)."""
from jarvis.mind.understand import rule_understand as r


def test_device_pages_and_lock_keys():
    assert r("프린터 연결")["args"]["page"] == "printers"
    assert r("에어팟 연결")["args"]["page"] == "bluetooth"
    assert r("마우스 감도")["args"]["page"] == "mousetouchpad"
    assert r("키보드 언어 바꿔")["args"]["page"] == "regionlanguage"
    assert r("캡스락 꺼")["intent"] == "notyet" and r("숫자 키 켜")["intent"] == "notyet"
    assert r("프린트 해줘")["args"]["key"] == "ctrl+p"
