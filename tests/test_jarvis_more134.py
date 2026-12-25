"""90묶음: '에어컨 선풍기 둘 다 꺼'는 둘 다 (전에는 에어컨만), '선풍기도 꺼줘'는 선풍기 (전에는 '선풍기도'를 못 찾음)."""
from jarvis.app import Jarvis
from jarvis.mind.understand import split_devices
from tests.test_jarvis_more52 import VHome


def test_split():
    assert split_devices("에어컨 선풍기 둘 다") == ["에어컨", "선풍기"]
    assert split_devices("선풍기도") == ["선풍기"] and split_devices("거실 불도") == ["거실 불"]
    assert split_devices("거실 불") == ["거실 불"] and split_devices("포도") == ["포도"]


def test_both_and_also(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle("에어컨 선풍기 둘 다 꺼")
    assert {(n, a) for n, a, _ in h.calls} == {("에어컨", "off"), ("선풍기 플러그", "off")}
    h.calls.clear()
    j.handle("에어컨 끄고 선풍기도 꺼줘")
    assert {(n, a) for n, a, _ in h.calls} == {("에어컨", "off"), ("선풍기 플러그", "off")}
    j.close()
