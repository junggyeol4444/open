"""188묶음: 앞 군말·이유·뒤 군말을 섞은 말. 시험 도구 tests/tools/combo_sweep.py (섞은 말 992개, 막는 말 250개).
- '야 불 꺼 제발'은 '야 불'이라는 기기를 찾았음 (고치기 전 54개 틀림).
- '불 끄지 마 제발'·'저기 에어컨 켜지 마 제발'처럼 하지 말라는 말 뒤에 군말이 붙으면 반대로 불을 끄고 에어컨을 켰음. 이제 하지 않음.
- '불 꺼야 하나?!!'는 끝이 '!!'라 묻는 말로 못 보고 불을 껐음. 이제 상태만 봄.
- '메모해 줘 우유 제발'처럼 적을 말에서는 '제발'을 빼지 않음."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r
from tests.test_jarvis_more52 import VHome


def test_combo():
    assert r("야 불 꺼 제발")["args"]["device"] == "불"
    assert r("저기 더우니까 에어컨 켜 빨리")["args"]["device"] == "에어컨"
    assert r("음 시끄러우니까 볼륨 줄여 ㅋㅋ")["args"]["op"] == "volume_down"
    assert r("야 컴퓨터 꺼 제발")["args"]["op"] == "shutdown"   # 컴퓨터 끄기는 늘 먼저 물음
    assert r("메모해 줘 우유 제발")["args"]["text"] == "우유 제발"


def test_dont_with_tail_does_nothing(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    for p in ("불 끄지 마 제발", "저기 에어컨 켜지 마 제발", "불 끄지 마 ㅋㅋ", "불 꺼야 하나?!!", "야 엄마가 불 끄래"):
        j.handle(p)
        assert not [c for c in h.calls if c[1] != "state"], (p, h.calls)
    j.close()
