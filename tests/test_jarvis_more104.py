"""한꺼번에 바퀴(75): '하지 마'·묻는 말·조건 말을 기기 이름과 섞어도 기기가 움직이지 않음 (전부는 tests/tools/home_safety_fuzz.py)."""
import itertools

import pytest

from jarvis.app import Jarvis
from tests.test_jarvis_more52 import VHome

DEVS = ["에어컨", "현관문", "선풍기"]
VERBS = [("켜", "켜"), ("꺼", "끄"), ("열어", "열"), ("잠가", "잠그")]
TMPL = ["{d} {s}지 마", "{d} {s}지 말고 그냥 둬", "{d} {v}야 하나", "{d} {v}도 돼?", "{d} {s}는 법", "더우면 {d} {v}줘",
        "{d} 빼고 다 {v}", "{d} {v}면 안 돼", "{d} {v}면 어떡해", "{d} 안 {v}도 돼", "혹시 {d} {v}졌어?"]


@pytest.mark.parametrize("d,vs", list(itertools.product(DEVS, VERBS)))
def test_device_never_moves(cfg, d, vs):
    v, s = vs
    moved = []
    for tp in TMPL:
        t = tp.format(d=d, v=v, s=s)
        j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
        h = VHome()
        j.registry.add(h)
        j.handle(t)
        j.close()
        if h.calls:
            moved.append((t, h.calls))
    assert not moved, moved   # 전에는 74개가 기기를 켜거나 끄거나 문을 열었음


@pytest.mark.parametrize("t,want", [("지금 선풍기 꺼", ("선풍기 플러그", "off", None)), ("선풍기 다시 켜줘", ("선풍기 플러그", "on", None)),
                                    ("에어컨 좀 켜 줄래?", ("에어컨", "on", None)), ("거실 불만 켜", ("거실 불", "on", None))])
def test_plain_commands_still_work(cfg, t, want):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle(t)
    j.close()
    assert h.calls == [want]


@pytest.mark.parametrize("t", ["메일 보내지 마", "방송 켜야 하나", "컴퓨터 꺼도 돼?", "팀 회의 취소하지 마", "어떻게 컴퓨터 꺼",
                               "김팀장한테 답장하지 말고 그냥 둬", "디스코드에 공지 보내면 안 돼", "알람 다 끄지 마"])
def test_risky_actions_not_even_asked(cfg, t):
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or False)
    j.handle(t)
    j.close()
    assert asked == [], (t, asked)   # 하지 말라는·묻는 말에는 허락을 묻는 일조차 시작하지 않음


@pytest.mark.parametrize("t,want", [
    ("거실 불 켜고 에어컨은 켜지 마", [("거실 불", "on", None)]),
    ("불 다 끄고 현관문은 그냥 둬", [("거실 불", "off", None), ("안방 불", "off", None)]),   # 전에는 현관문을 잠갔음
    ("에어컨은 그대로 두고 거실 불 꺼", [("거실 불", "off", None)]),                         # 전에는 에어컨을 껐음
    ("선풍기는 켜 두고 에어컨 꺼", [("에어컨", "off", None)]),
    ("에어컨 꺼줘 거실 불은 그냥 둬", [("에어컨", "off", None)]),                             # 전에는 거실 불을 껐음
    ("거실 불 말고 에어컨 켜줘", [("에어컨", "on", None)]),                                   # 전에는 거실 불을 켰음
    ("거실 불 끄고 에어컨 켜 둬", [("거실 불", "off", None), ("에어컨", "on", None)]),          # '켜 둬'는 켜는 것
])
def test_mixed_do_and_leave(cfg, t, want):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle(t)
    j.close()
    assert h.calls == want, t
