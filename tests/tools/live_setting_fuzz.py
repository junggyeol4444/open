"""방송 설정·디스코드 말 20개('방송 제목 X로 바꿔', '카테고리를 저스트 채팅으로 바꿔줘', '디스코드에 방송 시작 알림 보내줘', '10분 뒤에 디스코드에 알림 보내줘')가 맞게 가는지, 묻는 말·하지 말라는 말·시각 붙인 말은 하지 않는지 본다 (바꾸고 올리는 일은 실제로 할 때 늘 먼저 물음).

    python tests/tools/live_setting_fuzz.py
"""
import sys
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand as r
cases = [   # 말, 의도, args 일부
    ("방송 제목 오늘은 마크로 바꿔줘", "live_setting", {"field": "title", "value": "오늘은 마크"}), ("방송 제목 '오늘은 마크' 로 바꿔", "live_setting", {"value": "오늘은 마크"}),
    ("방송 제목 바꿔줘 오늘은 마크", "live_setting", {"value": "오늘은 마크"}), ("치지직 제목 오늘은 마크로 변경해줘", "live_setting", {"value": "오늘은 마크"}),
    ("제목 오늘은 마크로 바꿔", "chat", None), ("방송 카테고리 마인크래프트로 바꿔", "live_setting", {"field": "category", "value": "마인크래프트"}),
    ("카테고리 마인크래프트로 바꿔", "live_setting", {"field": "category", "value": "마인크래프트"}), ("카테고리를 저스트 채팅으로 바꿔줘", "live_setting", {"field": "category"}),
    ("방송 제목 뭐야", "live_setting", {"op": "get"}), ("지금 방송 제목 알려줘", "live_setting", {"op": "get"}),
    ("디스코드에 방송 시작 알림 보내줘", "discord_post", {"op": "announce"}), ("디스코드에 '오늘 8시 방송' 이라고 보내줘", "discord_post", {"message": "오늘 8시 방송"}),
    ("디스코드에 오늘 방송 쉰다고 올려줘", "discord_post", None),
    ("방송 제목 바꾸지 마", "notyet", None), ("방송 제목 바꿔도 돼?", "notyet", None), ("카테고리 바꿀까?", "notyet", None),
    ("이따가 방송 제목 바꿔줘 마크", "notyet", None), ("10분 뒤에 디스코드에 방송 시작 알림 보내줘", "notyet", None),
    ("디스코드에 공지 보내지 마", "notyet", None), ("디스코드에 방송 알림 보낼까?", "notyet", None),
]
bad = []
for t, intent, want in cases:
    u = r(t); a = u["args"]
    if u["intent"] != intent or (want and any(a.get(k) != v for k, v in want.items())):
        bad.append((t, intent, want, u["intent"], a))
for b in bad: print(b)
print(len(cases), "tried;", len(bad), "wrong")
