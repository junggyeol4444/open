"""166: '7시 알람 8시로 바꿔'는 맞춰 둔 알람을 옮김, '알람 소리 바꿔'는 아직 못 한다고, '평일마다'·'주말 빼고'·'월요일부터 금요일까지'·'토요일 일요일만'은 반복 알람, 깨우는 알람의 6시는 아침."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_alarm_words(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.handle("알람 7시")
    out = j.handle("7시 알람 8시로 바꿔")
    assert "07:00에서" in out and "08:00" in out
    assert "로 바꿔" not in j.handle("알람 뭐 있어")
    assert "아직 바꿀 수 없어요" in j.handle("알람 소리 바꿔")
    j.close()
    assert r("평일마다 7시 알람")["args"]["every"] == "weekdays:07:00"
    assert r("주말 빼고 7시에 깨워줘")["args"]["every"] == "weekdays:07:00"
    assert r("월요일부터 금요일까지 6시 반에 깨워줘")["args"]["every"] == "weekdays:06:30"
    assert r("주말마다 9시 알람")["args"]["every"] == "weekends:09:00"
    assert r("토요일 일요일만 10시에 깨워줘")["args"]["every"] == "weekends:10:00"
    assert r("평일 6시에 퇴근 알림")["args"]["every"] == "weekdays:18:00"   # 깨우는 말이 아니면 6시는 그대로 오후
