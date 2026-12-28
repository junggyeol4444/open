"""163묶음: 윈도우 설정 말 더 ('핫스팟 켜'는 전에 '핫스팟' 프로그램을 열려 했음, '잠금 화면'은 화면 읽기로 갔음).
설정 화면 주소는 Microsoft 'Launch the Windows Settings app' 문서의 ms-settings: 주소."""
from jarvis.mind.understand import rule_understand as r


def a(p):
    return r(p)["args"]


def test_settings_more():
    assert a("핫스팟 켜")["page"] == "network-mobilehotspot"
    assert a("잠금 화면 배경 바꿔")["page"] == "lockscreen"
    assert a("배터리 절약 모드 켜")["page"] == "batterysaver"
    assert a("와이파이 연결해")["page"] == "network-wifi"
    assert a("비행기 모드")["page"] == "network-airplanemode"
    assert a("잠금 화면") == {"op": "lock"}
    assert a("잠자기 모드") == {"op": "sleep"}
    assert a("충전 중이야?") == {"op": "battery"}
    assert r("핸드폰 충전 중이야")["intent"] == "chat"   # 폰은 컴퓨터 배터리가 아님
    assert r("핫스팟 비밀번호 뭐야")["intent"] != "system"


def test_thinker_opens_new_pages(cfg):
    from jarvis.app import Jarvis
    j = Jarvis(cfg, register_parts=False)
    opened = []
    j.thinker.open_url = opened.append
    out = j.handle("핫스팟 켜줘")
    assert opened == ["ms-settings:network-mobilehotspot"] and "직접" in out   # 화면만 열고 켜기는 사람이
    j.handle("잠금 화면 배경 바꿔")
    j.handle("배터리 절약 모드 켜")
    assert opened[1:] == ["ms-settings:lockscreen", "ms-settings:batterysaver"]
    j.close()


def test_mood_is_not_feedback():
    x = r("오늘 기분 별로야")
    assert x["intent"] == "chat" and x["feedback"] == 0   # 전에는 자비스 답 점수를 깎았음
    assert r("너 답 별로야")["feedback"] == -1


def test_shop_and_todo_by_name(cfg):
    assert a("계란 장보기에 추가") == {"op": "add", "text": "장보기: 계란"}
    assert a("장 볼 거 추가 계란") == {"op": "add", "text": "장보기: 계란"}
    assert a("장보기 목록에서 계란 빼")["op"] == "drop_name"
    from jarvis.app import Jarvis
    j = Jarvis(cfg, register_parts=False)
    j.handle("장보기에 계란이랑 우유 추가")
    j.handle("우유 사기 할 일에 추가")
    assert "여러 개" in j.handle("우유 할 일 지워")   # 둘이 맞으면 빼지 않고 물음
    assert "뺐어요" in j.handle("장보기 목록에서 계란 빼")
    assert "뺐어요" in j.handle("우유 사기 할 일 지워")
    left = j.handle("할 일 보여줘")
    assert "장보기: 우유" in left and "계란" not in left and "우유 사기" not in left
    j.close()
