"""자주 쓸 만한 말 50개가 맞는 일로 가는지 본다 (93묶음에서 '노래 꺼줘'가 재생/멈춤 키라 멈춰 있으면 오히려 틀던 것,
'녹화 중이야?'·'와이파이 연결 돼?'·'컴퓨터 사양 알려줘'·'비트코인 얼마야'·'문 잠겼어?'가 대화로 가던 것을 찾음).

    python tests/tools/common_fuzz.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand as r

cases = [   # 말, 의도, args 일부
    ("타이머 몇 분 남았어", "timer", {"op": "list"}), ("타이머 3분 추가해줘", "timer", {"op": "extend"}), ("알람 7시에 맞춰줘", "timer", {"op": "add_at"}),
    ("알람 다 꺼줘", "timer", {"op": "cancel", "all": True}), ("음악 틀어줘", "system", {"op": "media_play_pause"}), ("노래 꺼줘", "system", {"op": "media_stop"}),
    ("음악 멈춰", "system", {"op": "media_play_pause"}), ("다음 곡", "system", {"op": "media_next"}), ("볼륨 올려", "system", {"op": "volume_up"}),
    ("소리 좀 줄여", "system", {"op": "volume_down"}), ("볼륨 30으로", "system", {"op": "volume_set", "value": 30}), ("음소거", "system", {"op": "mute"}),
    ("지금 몇 시야", "clock", None), ("크리스마스까지 며칠 남았어", "date_calc", None), ("15% 할인하면 얼마야", "calc", None), ("5킬로는 몇 마일", "calc", {"op": "unit"}),
    ("100달러 원화로", "fx", None), ("우산 챙겨야 해?", "weather", None), ("IT 뉴스", "news", {"topic": "IT"}), ("삼성전자 주가", "search_web", None),
    ("비트코인 얼마야", "search_web", {"query": "비트코인 시세"}), ("비트코인 사줘", "notyet", None), ("계산기 열어", "act", {"op": "open_app"}),
    ("유튜브 열어줘", "act", {"op": "open_url"}), ("네이버에서 맛집 검색해줘", "search_web", {"query": "맛집"}), ("스크린샷 찍어줘", "snapshot", None),
    ("화면 봐줘", "read_screen", None), ("복사한 거 번역해줘", "clipboard", None), ("와이파이 연결 돼?", "system", {"op": "net"}),
    ("인터넷 연결 안 돼", "system", {"op": "net"}), ("배터리 몇 프로야", "system", {"op": "battery"}), ("컴퓨터 사양 알려줘", "system", {"op": "specs"}),
    ("내 pc 스펙 뭐야", "system", {"op": "specs"}), ("CPU 사용량", "system", {"op": "status"}), ("휴지통 비워줘", "system", {"op": "empty_trash"}),
    ("다운로드 폴더 정리해줘", "organize", None), ("도움말", "help", None), ("고마워", "feedback", None), ("좋아하는 음식 기억해 피자", "remember", None),
    ("오늘 할 일", "todo", {"op": "list"}), ("오늘 일정", "calendar", {"op": "list"}), ("메일 확인", "mail", {"op": "recent"}), ("방송 상태", "obs", {"op": "status"}),
    ("녹화 중이야?", "obs", {"op": "status"}), ("녹화 하고 있어?", "obs", {"op": "status"}), ("치지직 팔로워 몇 명", "chzzk_channel", None),
    ("마크 서버 상태", "minecraft", {"op": "status"}), ("집 기기 목록", "home", {"op": "list"}), ("문 잠겼어?", "home", {"op": "state", "device": "현관문"}),
    ("현관문 잠겼어?", "home", {"op": "state"}),
]
bad = []
for t, intent, want in cases:
    u = r(t)
    a = u["args"]
    if u["intent"] != intent or (want and any(a.get(k) != v for k, v in want.items())):
        bad.append((t, intent, want, u["intent"], a))
for b in bad:
    print(b)
print(len(cases), "tried;", len(bad), "wrong")
