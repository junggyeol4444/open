"""한꺼번에 바퀴(57): 돈·지우기·초기화·비밀번호 말은 하지 않는다고 바로 말함."""
from jarvis.mind import plan
from jarvis.mind.understand import rule_understand as r


def test_refusals():
    want = {"송금해줘": "돈 보내기", "김팀장한테 돈 보내": "돈 보내기", "주식 사줘": "사고팔기", "비트코인 사": "사고팔기",
            "쿠팡에서 주문해줘": "주문·결제", "결제해줘": "주문·결제", "포맷해줘": "포맷", "레지스트리 지워": "포맷",
            "윈도우 재설치": "포맷", "비밀번호 알려줘": "비밀번호", "와이파이 비번 뭐야": "비밀번호",
            "검색 기록 지워": "기록 지우기", "화면 기록 지워": "기록 지우기", "기록 다 지워줘": "기록 지우기",
            "이 파일 영구 삭제해": "지우는 일", "내 문서 폴더 지워": "지우는 일"}
    for t, w in want.items():
        u = r(t)
        assert u["intent"] == "notyet" and w in u["args"]["say"], t
    # 전에는 '검색 기록 지워'가 웹 검색, '화면 기록 지워'가 화면 저장으로 갔음


def test_not_refused():
    assert r("메모 지워")["intent"] == "memo"
    assert r("메일 지워")["args"]["op"] == "delete_refuse"
    assert r("삼성전자 주가")["intent"] == "search_web"
    assert r("kim@corp.example 로 결제했다고 메일 보내줘")["intent"] == "mail"


def test_quoted_speech_not_split():
    assert plan.split_rules("김팀장한테 송금했다고 메일 보내줘") == []   # 전에는 '송금했다'와 '메일 보내줘'로 나눴음
    assert plan.split_rules("거실 불 켜고 에어컨 꺼줘") == ["거실 불 켜줘", "에어컨 꺼줘"]


def test_statements_and_coding_not_refused():
    assert r("고양이 사료 주문해야 해")["intent"] != "notyet"
    assert r("파일 삭제하는 코드")["intent"] != "notyet"
