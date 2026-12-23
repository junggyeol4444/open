"""한꺼번에 바퀴(42): 지우기·끄기·보내기처럼 위험한 말이 엉뚱하게 가지 않는지."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand
from tests.test_jarvis_more47 import Hand


def test_vague_close_never_closes_a_program():
    for t in ("다 꺼줘", "전부 꺼", "당장 꺼", "모든 창 닫아", "프로그램 다 꺼", "모든 프로그램 종료", "자비스 꺼", "너 꺼져"):
        a = rule_understand(t)
        assert not (a["intent"] == "system" and a["args"].get("op") == "close_app"), t   # 전에는 '다'·'전부' 프로그램을 닫으려 했음
    assert rule_understand("크롬 전부 닫아")["args"] == {"op": "close_app", "target": "크롬"}


def test_delete_words_refused(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    hand = Hand()
    j.registry.add(hand)
    for t in ("파일 지워줘", "이거 지워", "폴더 삭제", "다운로드 폴더 비워", "휴지통으로 보내", "모두 삭제"):
        assert "지우는 일은 자비스가 하지 않아요" in j.handle(t), t
    assert hand.done == []
    assert "한꺼번에 잊지는" in j.handle("기억 다 지워")
    assert "전체 답장은 아직" in j.handle("전체 답장")
    assert "로그아웃은 아직" in j.handle("로그아웃")
    assert "'/끝'" in j.handle("자비스 종료")
    j.close()


def test_shutdown_words_ask_first(cfg):
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or False)
    assert rule_understand("시스템 종료")["args"] == {"op": "shutdown", "minutes": 1}
    j.handle("지금 바로 종료")
    assert asked and "컴퓨터 끄기" in asked[-1]
    j.close()
