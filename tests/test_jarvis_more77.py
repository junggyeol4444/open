"""한꺼번에 바퀴(44): 한글 숫자 말('다섯 시', '한 시간 반', '이십사 도')."""
from jarvis.app import Jarvis
from jarvis.mind.understand import korean_numbers, rule_understand
from tests.fakemail import RMail
from tests.test_jarvis_more52 import VHome


def test_korean_numbers_only_with_units():
    k = korean_numbers
    assert k("다섯 시에 알람") == "5시에 알람"
    assert k("한 시간 반 타이머") == "1시간 30분 타이머"
    assert k("삼십 분 타이머") == "30분 타이머"
    assert k("에어컨 이십사 도로") == "에어컨 24도로"
    assert k("볼륨 오십") == "볼륨 50" and k("밝기 칠십으로") == "밝기 70으로"
    assert k("자정에 불 꺼줘") == "0시에 불 꺼줘" and k("정오에 알려줘") == "낮 12시에 알려줘"
    for same in ("오도독", "사도 바울", "일 도와줘", "이분 누구야", "한시적으로", "한 번", "오늘 일정"):
        assert k(same) == same, same


def test_later_home_action_is_scheduled_not_now(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    out = j.handle("두 시간 뒤에 에어컨 꺼줘")   # 전에는 에어컨을 바로 껐음
    assert "예약" in out and h.calls == []
    j.close()


def test_words_reach_handlers(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "1시간 30분 타이머" in j.handle("한 시간 반 타이머")
    assert rule_understand("12시에 점심 알려줘")["args"]["text"] == "점심"   # 시각이 있으면 '점심'은 알릴 내용
    assert rule_understand("저녁 8시에 약 먹으라고 알려줘")["args"]["text"] == "약 먹으라고 하셨어요"
    j.registry.add(RMail())
    assert "쿠팡" in j.handle("두 번째 메일 읽어줘")   # 목록을 안 봤어도 '메일 확인'과 같은 목록으로
    assert "3번 메일이 없어요" in j.handle("세 번째 메일 읽어줘")
    j.close()


def test_typed_text_keeps_korean_numbers(cfg):
    from tests.test_jarvis_more47 import Hand
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    hand = Hand()
    j.registry.add(hand)
    j.thinker.fg_reader = lambda: {"title": "제목 없음 - 메모장"}
    j.thinker.open_wait = 0
    j.handle("메모장 열고 다섯 시 써줘")
    assert hand.done[-1] == {"op": "type", "text": "다섯 시"}
    j.close()


def test_brightness_after_aircon_is_screen(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle("에어컨 켜줘")
    j.handle("밝기 칠십으로")   # 전에는 에어컨에 밝기 70을 보냈음
    assert all(c[1] != "brightness" for c in h.calls)
    j.handle("거실 불 켜줘")
    j.handle("밝기 30으로")
    assert h.calls[-1] == ("거실 불", "brightness", 30)
    j.close()
