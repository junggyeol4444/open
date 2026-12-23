"""한꺼번에 바퀴(49): 자주 쓰는 명령 × 높임·부탁 말끝 (명령마다 같은 일로 가는지)."""
from jarvis.mind.understand import rule_understand

BASE = {"거실 불 켜": "home", "에어컨 꺼": "home", "메일 확인해": "mail", "오늘 일정 알려": "calendar", "날씨 알려": "weather",
        "5분 타이머 맞춰": "timer", "크롬 열어": "act", "메모장 닫아": "system", "소리 줄여": "system", "화면 잠가": "system",
        "뉴스 보여": "news", "할 일 보여": "todo", "메모 보여": "memo", "유튜브에서 고양이 찾아": "search_web", "내일 7시에 깨워": "timer",
        "30분 뒤에 알려": "remind", "컴퓨터 꺼": "system", "다운로드 폴더 열어": "act", "스크롤 내려": "act", "캡처해": "snapshot",
        "환율 알려": "fx", "마크 서버 상태 알려": "minecraft", "방송 시작해": "obs", "현관문 잠가": "home", "브리핑해": "briefing",
        "할 일에 청소 넣어": "todo", "알람 다 꺼": "timer", "전체 화면 해": "act"}
ENDS = ["줘", "주세요", "줄래", "줄래요", "줄 수 있어?", "주실래요", "줘요", " 줘", "주시겠어요?"]


def test_every_ending_goes_to_same_place():
    bad = []
    for stem, want in BASE.items():
        for e in ENDS:
            t = stem + e
            got = rule_understand(t)["intent"]
            if got != want:
                bad.append((t, want, got))
    assert bad == []


def test_endings_do_not_touch_typed_text():
    from jarvis.mind.understand import _casual
    assert _casual("메모장에 '열어줄래요' 써줘") == "메모장에 '열어줄래요' 써줘"
