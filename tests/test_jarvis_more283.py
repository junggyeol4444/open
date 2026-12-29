"""263묶음: '병원 어디'·'지금 문 연 약국'·'서울역까지 얼마나 걸려'는 네이버 검색 (전에는 대화), '내 위치'는 모른다고 말함 (위치 정보를 쓰지 않음)."""
from jarvis.mind.understand import rule_understand as r


def test_places():
    assert r("병원 어디")["args"]["query"] == "근처 병원"
    assert r("지금 문 연 약국")["args"]["query"] == "문 연 약국"
    assert r("서울역까지 얼마나 걸려")["args"]["query"] == "서울역 가는 길"
    assert r("내 위치")["intent"] == "notyet"
    assert r("병원 가야 하나")["intent"] != "search_web"
