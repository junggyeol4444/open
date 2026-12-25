"""87묶음: '카테고리를 저스트 채팅으로', 시각·'이따가' 붙인 방송 설정·디스코드 글·장면 바꾸기는 지금 하지 않음."""
import pytest

from jarvis.mind.understand import rule_understand as r


def test_category_multiword():
    u = r("카테고리를 저스트 채팅으로 바꿔줘")
    assert u["intent"] == "live_setting" and u["args"]["field"] == "category" and u["args"]["value"] == "저스트 채팅"


@pytest.mark.parametrize("t", ["이따가 방송 제목 바꿔줘 마크", "10분 뒤에 디스코드에 방송 시작 알림 보내줘", "10분 뒤에 장면 게임으로 바꿔", "이따가 에어컨 온도 바꿔줘"])
def test_later_not_now(t):
    assert r(t)["intent"] == "notyet", t   # 전에는 바로 했음
