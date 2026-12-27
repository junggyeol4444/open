"""152: 'KTX 시간표', '서울역 가는 길', '근처 약국', '택배 조회'는 검색 결과 페이지만 엶 (언어 모델 없이). '에어컨 켜지게 해줘'."""
from jarvis.mind.understand import rule_understand as r


def test_lookup_searches():
    for t, q in (("KTX 시간표", "KTX 시간표"), ("서울역 가는 길", "서울역 가는 길"), ("근처 약국 어디야", "근처 약국"),
                 ("택배 조회 1234567890", "택배 조회 1234567890"), ("로또 당첨 번호 알려줘", "로또 당첨 번호"), ("버스 시간표 알려줘", "버스 시간표")):
        u = r(t)
        assert u["intent"] == "search_web" and u["args"]["query"] == q, (t, u)
    for t in ("근처에 있는 거 다 꺼줘", "회의 시간표 보여줘"):
        assert r(t)["intent"] != "search_web", t


def test_become_on():
    a = r("에어컨 켜지게 해줘")["args"]
    assert a["device"] == "에어컨" and a["action"] == "on"
    a = r("에어컨 30분 뒤에 켜지게 해줘")["args"]
    assert a["delay_min"] == 30 and a["action"] == "on"
