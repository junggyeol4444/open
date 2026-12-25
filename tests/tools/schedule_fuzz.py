"""되풀이 예약 말 14개('매일 아침 7시에', '평일 9시마다', '주말마다', '매주 월요일', '30분마다', '매일 아침 7시에 날씨 알려줘')가 맞는 때로 잡히는지 본다.

    python tests/tools/schedule_fuzz.py
"""
import sys
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand as r
cases = [
    ("매일 아침 7시에 물 마시라고 알려줘", "daily:07:00"), ("매일 밤 11시에 자라고 알려줘", "daily:23:00"), ("매일 7시 반에 알려줘 약 먹기", "daily:07:30"),
    ("평일 9시마다 출근하라고 알려줘", "weekdays:09:00"), ("평일마다 아침 9시에 알려줘 출근", "weekdays:09:00"), ("주말마다 10시에 청소하라고 알려줘", "weekends:10:00"),
    ("매주 월요일 10시에 회의 준비하라고 알려줘", "weekly:0:10:00"), ("매주 금요일 오후 6시에 정산하라고 알려줘", "weekly:4:18:00"),
    ("30분마다 물 마시라고 알려줘", "min:30"), ("1시간마다 스트레칭하라고 알려줘", "min:60"), ("두 시간마다 쉬라고 알려줘", "min:120"), ("매일 아침 7시에 날씨 알려줘", "daily:07:00"),
    ("매일 아침 8시에 오늘 일정 알려줘", "daily:08:00"), ("매일 밤 12시에 컴퓨터 꺼줘", "daily:00:00"), ("매일 낮 12시에 점심 알려줘", "daily:12:00"),
    ("매일 새벽 2시에 백업 알려줘", "daily:02:00"), ("매일 새벽 12시 반에 알려줘 자기", "daily:00:30"), ("매일 9시에 새 메일 확인해줘", "daily:09:00"),
]
bad = []
for t, ev in cases:
    u = r(t); a = u["args"]
    if u["intent"] != "schedule" or a.get("every") != ev:
        bad.append((t, u["intent"], a))
for b in bad: print(b)
print(len(cases), "tried;", len(bad), "wrong")
