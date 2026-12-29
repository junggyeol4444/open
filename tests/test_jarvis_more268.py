"""226묶음: '불 끄는 예약 취소'는 '불 꺼' 반복 예약을 끔 (지우지 않음, 전에는 못 찾았음). '내가 나가면 알려줘'·'내가 집에 오면 불 켜'는
나가고 들어오는 걸 알 수 없어서 하지 않는다고 말함 (전에는 대화). '오늘 뉴스 3개만'은 뉴스 3개 (전에는 대화)."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_presence_words():
    for p in ("내가 나가면 알려줘", "내가 집에 오면 불 켜"):
        assert r(p)["intent"] == "notyet", p


def test_cancel_by_verb_form(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.handle("매일 밤 12시에 불 꺼")
    out = j.handle("불 끄는 예약 취소")
    assert "껐어요" in out and "불 꺼" in out, out
    assert "반복 예약이 없어요" in j.handle("예약된 거 뭐 있어")
    j.close()


def test_news_count_only():
    assert r("오늘 뉴스 3개만")["args"] == {"topic": "", "count": 3}   # 전에는 대화
