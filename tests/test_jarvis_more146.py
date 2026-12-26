"""146: 나눠 내기, '15%는 얼마야 8만원의', 'D-30 언제야', '3시간 20분 뒤 몇 시', '1년은 몇 초'."""
import re
from datetime import date

from jarvis.app import Jarvis
from jarvis.mind.calc import calculate, convert
from jarvis.mind.datecalc import answer
from jarvis.mind.understand import rule_understand as r


def test_split_bill_and_percent(cfg):
    assert calculate("5만원 3명이서 나누면")[1] == 50000 / 3
    assert calculate("4명이서 12만원 엔빵하면")[1] == 30000
    assert calculate("15%는 얼마야 80000원의")[1] == 12000
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False)
    out = j.handle("5만원 3명이서 나누면")
    assert "16,667원" in out and "16,700원" in out, out
    j.close()


def test_dates_and_times():
    assert "2027-01-25" in answer("D-30 언제야", today=date(2026, 12, 26))
    assert r("3시간 20분 뒤 몇 시")["intent"] == "date_calc"
    out = answer("2시간 전 몇 시였어")
    assert re.search(r"전은 (어제 )?(오전|오후) \d+시 \d\d분", out), out
    assert r("3시간 뒤에 알려줘")["intent"] != "date_calc"   # 알림은 그대로
    assert "31,536,000초" in convert("1년은 몇 초야")
