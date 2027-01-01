"""351~358묶음: '세탁기 언제 끝나' (맞춘 타이머가 없으면 그 기기 상태를 봄), '가습기 물 없어?' (전에는 '가습기 물 없어'라는 기기를 찾았음),
'1파운드 몇 킬로' (전에는 대화), '시속 100km 초속', '로또 번호 뽑아줘' (1~45 중 6개, 재미로만)."""
import re

from jarvis.app import Jarvis
from jarvis.mind.calc import convert
from jarvis.mind.understand import rule_understand as r


def test_routes():
    assert r("세탁기 언제 끝나")["args"] == {"op": "left", "label": "세탁기"}
    assert r("가습기 물 없어?")["args"] == {"op": "state", "device": "가습기"}
    assert r("1파운드 몇 킬로")["args"] == {"op": "unit"}
    assert convert("1파운드 몇 킬로") == "1파운드 = 0.453592킬로그램"
    assert r("시속 100km 초속")["args"] == {"op": "unit"}
    assert convert("시속 100km 초속") == "시속 100km = 초속 27.78m"
    assert convert("10마일은 몇 킬로미터야").startswith("10마일 = 16.09344")
    assert r("로또 번호 뽑아줘")["args"] == {"op": "lotto"}


def test_lotto_e2e(cfg):
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    out = j.handle("로또 번호 뽑아줘")
    ns = [int(x) for x in re.findall(r"\d+", out.split(":")[-1])]
    assert len(ns) == 6 and len(set(ns)) == 6 and all(1 <= n <= 45 for n in ns) and "사지는 않아요" in out
    assert "타이머가 없어요" in j.handle("세탁기 언제 끝나")   # 집 기기 부품이 없으면 타이머만 봄
    j.close()
