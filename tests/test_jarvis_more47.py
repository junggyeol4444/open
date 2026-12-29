"""열네 번째 바퀴: 조건 달린 집 기기 말, 방금 한 것 되돌리기, 자주 시킨 것, 오늘 나눈 얘기, 돋보기·글자 크기."""
from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part
from jarvis.mind.understand import rule_understand
from jarvis.parts.home import Device
from tests.test_jarvis_more46 import Home


def _home(cfg, ask=lambda q: True):
    j = Jarvis(cfg, register_parts=False, ask=ask)
    h = Home()
    h.devs.append(Device("ac", "x", "에어컨", "climate", "off", {}))
    j.registry.add(h)
    return j, h


def _acts(h):
    return [(d["name"] if isinstance(d, dict) else d, a) for d, a in h.acts]


def test_conditional_routing():
    a = rule_understand("에어컨 꺼져 있으면 켜줘")["args"]
    assert a["action"] == "on" and a["if_state"] == "off" and a["device"] == "에어컨"   # 전에는 'off'로 알아들었음
    a = rule_understand("거실 불이 켜져있으면 꺼줘")["args"]
    assert a["action"] == "off" and a["if_state"] == "on" and a["device"] == "거실 불"


def test_conditional_acts_only_when_state_matches(cfg):
    j, h = _home(cfg)
    assert "에어컨: 켰어요" in j.handle("에어컨 꺼져 있으면 켜줘")
    out = j.handle("선풍기 플러그 꺼져 있으면 켜줘")   # 이미 켜져 있음
    assert "그대로 뒀어요" in out and _acts(h) == [("에어컨", "on")]
    j.close()


def test_again_is_not_all(cfg):
    j, h = _home(cfg)
    out = j.handle("불 다시 꺼줘")   # '다시'의 '다'는 '다 꺼줘'가 아님
    assert "골라 주세요" in out and not h.acts
    j.close()


def test_undo_routing():
    assert rule_understand("방금 한 거 되돌려줘")["args"]["op"] == "undo"
    assert rule_understand("되돌려줘")["args"]["op"] == "undo"
    a = rule_understand("방금 켠 불 다시 꺼줘")["args"]
    assert a == {"op": "undo", "expect": "on", "device": "불"}
    assert rule_understand("창 원래대로 해줘")["intent"] == "window_snap"
    assert rule_understand("말투 원래대로 해줘")["intent"] == "style"


def test_undo_only_last_device(cfg):
    j, h = _home(cfg)
    assert "되돌릴 게 없어요" in j.handle("되돌려줘")
    j.handle("에어컨 켜줘")
    out = j.handle("방금 켠 불 다시 꺼줘")   # 방금 켠 건 에어컨이라 불은 그대로
    assert "그대로 뒀어요" in out and _acts(h) == [("에어컨", "on")]
    j.handle("안방 불 켜줘")
    out = j.handle("방금 켠 불 다시 꺼줘")
    assert "되돌렸어요" in out and _acts(h)[-1] == ("안방 불", "off")
    assert sum(1 for n, a in _acts(h) if n == "거실 불") == 0   # 거실 불은 건드리지 않음 (전에는 둘 다 껐음)
    assert "되돌릴 게 없어요" in j.handle("되돌려줘")   # 같은 걸 두 번 되돌리지 않음
    j.close()


def test_generic_undo_needs_home_right_before(cfg):
    j, h = _home(cfg)
    j.handle("안방 불 켜줘")
    j.handle("별명 뭐 있어")
    out = j.handle("방금 한 거 되돌려줘")
    assert "집 기기가 아니라서" in out and _acts(h) == [("안방 불", "on")]
    j.close()


def test_usage_stats(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    for t in ("별명 뭐 있어", "별명 뭐 있어", "말투 설정 보여줘"):
        j.handle(t)
    assert rule_understand("요즘 나 뭐 많이 시켰어")["intent"] == "usage_stats"
    assert rule_understand("내가 자주 먹는 음식 뭐야")["intent"] != "usage_stats"
    out = j.handle("요즘 나 뭐 많이 시켰어")
    assert "3번 말씀하셨고" in out and "1. 별명 배우기 2번" in out
    j.close()


def test_today_talk_routing():
    assert rule_understand("오늘 나랑 무슨 얘기 했어")["intent"] == "recall"
    assert rule_understand("어제 무슨 얘기 나눴어")["intent"] == "recall"


class Hand(Part):
    kind = Kind.ACT
    name = "hand"
    needs = Needs(1, 0)

    def __init__(self):
        super().__init__(None)
        self.done = []

    def _call(self, **kw):
        self.done.append(kw)
        return True


def test_zoom_keys(cfg):
    for t, k in [("화면 확대해줘", "win+oem_plus"), ("돋보기 켜줘", "win+oem_plus"), ("돋보기 꺼줘", "win+esc"),
                 ("화면 축소해줘", "win+oem_minus"), ("글자 크게 해줘", "ctrl+oem_plus"), ("글자 작게 해줘", "ctrl+oem_minus"),
                 ("글자 원래대로", "ctrl+0")]:
        assert rule_understand(t)["args"]["key"] == k, t
    assert rule_understand("화면 확대해서 읽어줘")["intent"] == "read_screen"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    hand = Hand()
    j.registry.add(hand)
    j.thinker.fg_reader = lambda: {"title": "자비스"}
    out = j.handle("돋보기 켜줘")   # 윈도우 키 조합은 채팅 창이 앞이어도 누름
    assert "Win+'+'(돋보기 확대)" in out and hand.done[-1] == {"op": "hotkey", "key": "win+oem_plus"}
    n = len(hand.done)
    assert "누르지 않았어요" in j.handle("글자 크게 해줘") and len(hand.done) == n   # 글자 크기는 채팅 창이면 안 누름
    j.close()


def test_control_vk_keys():
    from jarvis.parts.control import _VK

    assert _VK == {"oem_plus": 0xBB, "oem_minus": 0xBD, "oem_period": 0xBE}   # 280묶음: 이모지 창 Win+마침표


def test_today_talk_shows_records(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.handle("기억해줘: 차는 아반떼")
    out = j.handle("오늘 나랑 무슨 얘기 했어")
    assert "오늘 대화" in out and "차는 아반떼" in out
    j.close()
