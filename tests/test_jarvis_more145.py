"""145: 기억 말 다듬기 ('기억해 둬'의 '둬', '내 생일'에 엄마 생일 섞기, '뭐 기억하고 있어', '내 생일 4월 2일로 바꿔줘')."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def _j(cfg):
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    return Jarvis(cfg, register_parts=False, ask=lambda q: True)


def test_remember_trailing_and_empty(cfg):
    assert r("내 차 번호는 12가 3456이야 기억해 둬")["args"]["fact"] == "내 차 번호는 12가 3456이야"
    assert r("기억해 줘")["args"]["fact"] == ""
    j = _j(cfg)
    assert j.handle("기억해 줘").startswith("무엇을 기억할지")
    assert "기억해줘" not in j.handle("기억해 둬")
    j.close()


def test_mine_vs_others(cfg):
    j = _j(cfg)
    j.handle("내 생일은 3월 5일이야 기억해")
    j.handle("엄마 생일은 7월 1일. 기억해 줘")
    out = j.handle("내 생일 언제야")
    assert "3월 5일" in out and "7월 1일" not in out, out
    assert "7월 1일" in j.handle("엄마 생일 언제야")
    j.handle("팀장님 이름은 김철수야 기억해")
    assert "김철수" not in j.handle("내 이름 뭐야")   # 남의 이름을 내 이름이라고 하지 않음
    j.close()


def test_view_and_fix(cfg):
    assert r("뭐 기억하고 있어")["intent"] == "memory_view"
    assert r("나에 대해 뭐 알아")["intent"] == "memory_view"
    j = _j(cfg)
    j.handle("내 생일은 3월 5일이야 기억해")
    j.handle("나 오이 싫어해 기억해")
    assert "기억하는 것 2개" in j.handle("뭐 기억하고 있어")
    assert j.handle("내 생일 4월 2일로 바꿔줘").startswith("고쳤어요")
    out = j.handle("내 생일 언제야")
    assert "4월 2일" in out and "3월 5일" not in out, out
    assert "오이" in j.handle("내가 싫어하는 음식 뭐야")
    j.handle("엄마 전화번호는 010-1111-2222야 기억해")
    assert "010-1111-2222" in j.handle("엄마 연락처 뭐였지")
    j.close()


def test_fix_needs_existing_fact(cfg):
    j = _j(cfg)
    out = j.handle("내 닉네임 독고필로 바꿔줘")   # 기억이 없으면 고치지 않음
    assert not out.startswith("고쳤어요")
    j.close()
