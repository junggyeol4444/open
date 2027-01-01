"""367~374묶음: '내일 오후 3시 회의 잡고 김팀장한테 메일 보내'를 일정 넣기와 메일 쓰기로 나눔 (전에는 메일만),
'저녁 메뉴 골라줘 짜장 짬뽕', '오늘 뭐 입지'(날씨), '디스크 꽉 찼어', '메모리 부족해', '팬 소리 커', '크롬 멈췄어'(닫는 법 안내), '내 ip'."""
from jarvis.mind import plan
from jarvis.mind.understand import rule_understand as r


def test_routes():
    parts = plan.split_rules("내일 오후 3시 회의 잡고 김팀장한테 메일 보내")
    assert [r(p)["intent"] for p in parts] == ["calendar", "mail"]
    assert r(parts[0])["args"]["op"] == "add"
    assert r("저녁 메뉴 골라줘 짜장 짬뽕")["args"] == {"op": "pick", "items": "짜장, 짬뽕"}
    assert r("오늘 뭐 입지")["intent"] == "weather"
    assert r("디스크 꽉 찼어")["args"] == {"op": "disk", "drive": "C"}
    assert r("메모리 부족해")["args"] == {"op": "top", "by": "ram"}
    assert r("팬 소리 커")["args"]["op"] == "top"
    x = r("크롬 멈췄어")
    assert x["intent"] == "notyet" and "크롬 꺼줘" in x["args"]["say"]
    assert r("크롬 꺼줘")["args"]["op"] == "close_app"
    assert r("내 ip")["args"] == {"op": "ip"}
