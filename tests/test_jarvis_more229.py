"""187묶음: '나에 대해 뭐 알아'·'내가 기억하라고 한 거 다 보여줘'·'내 정보 뭐 알고 있어'는 기억 보기 (전에는 그냥 대화).
'오늘 음력 며칠'·'다음 공휴일 언제야'는 네이버 검색 (자비스에는 음력·공휴일 표가 없음. 전에는 그냥 대화이거나 내 일정에서 찾았음).
'장보기 다 했어'처럼 할 일 이름으로 끝내기는 원래대로 (목록에 있는 이름일 때만)."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_memory_and_search_words():
    assert r("나에 대해 뭐 알아")["intent"] == "memory_view"
    assert r("내가 기억하라고 한 거 다 보여줘")["intent"] == "memory_view"
    assert r("내 컴퓨터 사양 뭐야")["intent"] == "system"
    assert r("오늘 음력 며칠")["args"] == {"query": "오늘 음력 며칠", "site": "네이버"}
    assert r("다음 공휴일 언제야")["intent"] == "search_web"
    assert r("회의 언제야")["intent"] == "calendar"


def test_done_by_name_still_works(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.handle("할 일 추가 장보기")
    assert "끝낸 걸로" in j.handle("장보기 다 했어")
    j.close()
