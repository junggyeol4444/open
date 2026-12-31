"""313~318묶음: '물 마시기 알림 그만'이 '물 마시라고' 반복 알림을 끔, '예약 다 지워'는 지우지 않고 다 끔 (먼저 물음),
'쇼핑 리스트 보여줘', '음악 틀고 소리 키워', '알람 7시랑 7시 반에 맞춰', '컴퓨터 끄기 전에 저장해'는 끄지 않음."""
from jarvis.app import Jarvis
from jarvis.mind import plan
from jarvis.mind.understand import rule_understand as r


def test_routes():
    assert r("쇼핑 리스트 보여줘")["args"] == {"op": "list", "word": "장보기"}
    assert r("쇼핑하러 가자")["intent"] == "chat"
    assert r("예약 다 지워")["args"] == {"op": "cancel_all"}
    x = r("컴퓨터 끄기 전에 저장해")
    assert x["intent"] == "notyet" and "아무것도 하지 않았어요" in x["args"]["say"]
    assert r("컴퓨터 꺼")["args"]["op"] == "shutdown"
    assert plan.split_rules("알람 7시랑 7시 반에 맞춰") == ["7시 알람", "7시 반 알람"]
    parts = plan.split_rules("음악 틀고 소리 키워")
    assert [r(p)["args"]["op"] for p in parts] == ["media_play_pause", "volume_up"]


def test_cancel_by_stem_and_all(cfg):
    asked = []
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or True)
    j.handle("매달 1일에 월세 내라고 알려줘")
    j.handle("30분마다 물 마시라고 알려줘")
    assert "물 마시라고" in j.handle("물 마시기 알림 그만")
    assert len(j.memory.schedules()) == 1
    out = j.handle("예약 다 지워")
    assert "껐어요 (지우지 않았어요)" in out and asked and "다 끌까요" in asked[-1]
    assert j.memory.schedules() == []
    j.close()
