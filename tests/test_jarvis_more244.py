"""202묶음: '저녁에 운동 알려줘'·'아침에 알려줘 우유'는 오늘 그때가 아직이면 오늘, 지났으면 내일 그 시각(아침 8시·저녁 18시…)에 알림,
그렇게 정했다고 말함 (전에는 대화로 갔음)."""
import datetime

from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_part_of_day_reminder(cfg):
    assert r("저녁에 운동 알려줘")["intent"] == "remind"
    assert r("아침에 알려줘 우유")["intent"] == "remind"
    assert r("저녁에 날씨 알려줘")["intent"] == "weather"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    out = j.handle("저녁에 운동 알려줘")
    want = datetime.date.today() + datetime.timedelta(days=0 if datetime.datetime.now().hour < 18 else 1)
    assert f"{want:%m-%d}" in out and "18:00" in out and "운동" in out, out
    j.close()


def test_memo_search_words():
    assert r("메모 검색 회의")["args"] == {"op": "find", "query": "회의"}   # 전에는 '메모해줘 검색 회의'를 찾았음
    assert r("메모 찾기 회의")["args"]["query"] == "회의"
    assert r("메모 우유")["args"] == {"op": "add", "text": "우유"}
