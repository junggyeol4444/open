"""88묶음: '10분 뒤에 메일 확인해줘'·'내일 아침 7시에 날씨 알려줘'는 그때 한 번 봄 (전에는 바로 봤거나 '날씨'라는 말만 알렸음)."""
import time

import pytest

from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


@pytest.mark.parametrize("t,text", [("10분 뒤에 메일 확인해줘", "메일 확인해줘"), ("30분 뒤에 새 메일 있는지 봐줘", "새 메일 있는지 봐줘"),
                                    ("10분 뒤에 날씨 알려줘", "날씨 알려줘"), ("내일 아침 7시에 날씨 알려줘", "날씨 알려줘")])
def test_once(t, text):
    u = r(t)
    assert u["intent"] == "schedule" and u["args"]["op"] == "once" and u["args"]["text"] == text, (t, u)


def test_still_remind_and_repeat():
    assert r("10분 뒤에 메일 확인하라고 알려줘")["intent"] == "remind"
    assert r("매일 9시에 새 메일 확인해줘")["args"]["every"] == "daily:09:00"


def test_once_saved(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)   # 예약을 만들 때는 원래대로 먼저 물음
    out = j.handle("10분 뒤에 메일 확인해줘")
    rows = j.thinker.memory.schedules()
    assert rows and rows[-1][2] == "메일 확인해줘" and rows[-1][3].startswith("once:"), out
    assert 540 <= rows[-1][4] - time.time() <= 660
    j.close()
