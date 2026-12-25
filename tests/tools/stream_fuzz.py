"""방송·녹화·방송 설정·마크 서버·방송 통계 말 22개('송출 시작', '스트리밍 시작해', '방송 그만할래', '방송 몇 시간 했어')가 맞는 일로 가는지 본다 (말 알아듣기만, 켜고 끄기는 실제로 할 때 늘 먼저 물음).

    python tests/tools/stream_fuzz.py
"""
import sys
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand as r
cases = [
    ("방송 켜줘", "obs", "start_stream"), ("방송 시작해줘", "obs", "start_stream"), ("송출 시작", "obs", "start_stream"), ("방송 시작", "obs", "start_stream"), ("스트리밍 시작해", "obs", "start_stream"),
    ("방송 꺼줘", "obs", "stop_stream"), ("방송 종료해줘", "obs", "stop_stream"), ("방송 끝내자", "obs", "stop_stream"), ("송출 중지", "obs", "stop_stream"), ("방송 그만할래", "obs", "stop_stream"),
    ("녹화 시작해줘", "obs", "start_record"), ("녹화 시작", "obs", "start_record"), ("녹화 꺼줘", "obs", "stop_record"), ("녹화 멈춰", "obs", "stop_record"),
    ("방송 제목 오늘은 마크로 바꿔줘", "live_setting", None), ("방송 제목 바꿔 오늘은 마크", "live_setting", None), ("카테고리 마인크래프트로 바꿔", "live_setting", None),
    ("마크 서버에 공지 보내 곧 점검", "minecraft", None), ("마크 서버 접속자 몇 명", "minecraft", None), ("마크 서버 상태", "minecraft", None),
    ("방송 몇 시간 했어", "stream_report", None), ("오늘 방송 통계", "stream_report", None),
]
bad = []
for t, intent, op in cases:
    u = r(t)
    if u["intent"] != intent or (op and u["args"].get("op") != op):
        bad.append((t, intent, op, u["intent"], u["args"]))
for b in bad: print(b)
print(len(cases), "tried;", len(bad), "wrong")
