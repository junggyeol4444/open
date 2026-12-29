"""243~246묶음: '청소기 충전하러 보내'(충전대로), '집중 25분'(전에는 대화), 택시 부르기는 하지 않음, '146번 버스 언제 와'·'지하철 막차'는 검색 (번호 없는 버스는 물어봄)."""
from jarvis.mind.understand import rule_understand as r


def test_focus_short():
    a = r("집중 25분")
    assert a["intent"] == "focus" and a["args"]["work"] == 25
    assert r("집중 50분 시작")["args"]["work"] == 50


def test_taxi_bus():
    assert r("택시 불러줘")["intent"] == "notyet"
    assert r("146번 버스 언제 와")["args"]["query"] == "146번 버스 도착 정보"
    assert r("지하철 막차")["args"]["query"] == "지하철 막차 시간"
    assert r("버스 언제 와")["intent"] == "notyet"


def test_vacuum_dock():
    for p in ("청소기 충전하러 보내", "로봇청소기 집으로 보내", "청소기 복귀시켜"):
        a = r(p)["args"]
        assert a["action"] == "off" and a["device"].endswith("청소기"), (p, a)   # vacuum 은 off = return_to_base


def test_night_battery_mode():
    assert r("야간 모드")["args"]["page"] == "nightlight"
    assert r("블루라이트 차단")["args"]["page"] == "nightlight"
    assert r("저전력 모드")["args"]["page"] == "batterysaver"
    assert r("야간")["intent"] != "system"


def test_mc_verb_first_and_chat_save():
    assert r("마크 밴 steve")["args"]["cmd"] == "ban steve"
    assert r("마크 킥 steve")["args"]["cmd"] == "kick steve"
    assert r("마크 전체 공지 점검 10분 전")["args"]["cmd"] == "say 점검 10분 전"
    assert r("시청자 채팅 저장해")["intent"] == "notyet"   # 시청자 채팅은 저장하지 않음
    assert r("채팅 읽어줘")["intent"] == "stream_chat"
