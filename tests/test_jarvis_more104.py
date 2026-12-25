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
