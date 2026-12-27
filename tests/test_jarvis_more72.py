"""한꺼번에 바퀴(39): 파일·일정 고치기·메일 말."""
import os
import time
from datetime import datetime, timedelta

from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand
from tests.fakemail import RMail
from tests.test_jarvis_more49 import ev
from tests.test_jarvis_more55 import EditCal


def test_this_mail_to_todo_and_spam(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    m = RMail()
    j.registry.add(m)
    j.handle("김팀장 메일 읽어줘")
    out = j.handle("이 메일 할 일로 넣어줘")
    assert "회의 시간 변경" in out   # 전에는 '이 메일'이라는 할 일을 만들었음
    assert "회의 시간 변경" in j.handle("할 일 뭐 있어")
    assert "지우기는 하지 않아요" in j.handle("스팸 지워줘")
    j.close()


def test_send_to_address_needs_real_body(cfg):
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or True)
    m = RMail()
    j.registry.add(m)
    out = j.handle("kim@corp.example 으로 회의록 보내줘")
    assert "파일을 붙여 보내기는 아직 못 해요" in out and m.sent == [] and not asked   # 전에는 본문 '회의록 보내줘'를 보냄
    j.handle('kim@corp.example 으로 "오늘 늦어요" 보내줘')
    assert m.sent[-1]["to"] == "kim@corp.example" and m.sent[-1]["body"] == "오늘 늦어요" and asked
    j.close()


def test_calendar_day_shift_and_conflicts(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    now = datetime.now().replace(second=0, microsecond=0)
    cal = EditCal([ev("팀 회의", now + timedelta(hours=2), now + timedelta(hours=3)),
                   ev("팀 회의2", now + timedelta(hours=2, minutes=30), now + timedelta(hours=4)),
                   ev("치과", now + timedelta(days=1, hours=1), now + timedelta(days=1, hours=2))])
    j.registry.add(cal)
    assert "겹치는 일정 1쌍" in j.handle("회의 겹치는 거 있어?")
    d = (now + timedelta(days=2, hours=1)).strftime("%m-%d")   # 치과는 내일 1시간 뒤라, 밤 11시 넘어 돌리면 날짜가 하루 더 넘어감
    assert d in j.handle("치과 하루 미뤄줘")
    assert rule_understand("치과 이틀 앞당겨줘")["args"]["delta_min"] == -2880
    j.close()


def test_recent_changed_files(cfg, tmp_path):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    (tmp_path / "Documents").mkdir()
    f = tmp_path / "Documents" / "기획서.txt"
    f.write_text("x", encoding="utf-8")
    old = tmp_path / "Documents" / "옛날.txt"
    old.write_text("x", encoding="utf-8")
    t = time.time() - 10 * 86400
    os.utime(old, (t, t))
    j.thinker.home_dir = tmp_path
    out = j.handle("오늘 만든 파일")
    assert "기획서.txt" in out and "옛날.txt" not in out
    j.close()


def test_name_change_words():
    assert rule_understand("파일 이름 바꿔줘")["intent"] in ("chat", "notyet")   # 호출어 바꾸기 안내로 가지 않음
