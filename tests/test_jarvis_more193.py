"""150묶음: '밥 먹고 컴퓨터 꺼줘'처럼 하는 일이 끝나는 때에 할 일은 못 한다고, '다운로드 끝나면 컴퓨터 꺼줘'는 알리기만, '영화 보게 불 꺼줘'는 불만."""
from jarvis.app import Jarvis
from jarvis.mind.understand import drop_leave, rule_understand as r
from tests.test_jarvis_more52 import VHome


def test_activity_when_not_done(cfg):
    for p in ("밥 먹고 컴퓨터 꺼줘", "샤워하고 나서 불 꺼줘", "영상 다 보면 꺼줘", "게임 하고 나서 방송 꺼줘"):
        assert r(p)["intent"] == "notyet", p   # 전에는 '밥 먹고 컴퓨터 꺼줘'가 바로 끄기로 갔음
    assert "'밥 먹고' 다음이 언제인지" in r("밥 먹고 컴퓨터 꺼줘")["args"]["say"]
    assert r("밥 먹고 올게")["intent"] == "chat"


def test_download_then_only_notifies():
    a = r("다운로드 끝나면 컴퓨터 꺼줘")["args"]
    assert a == {"op": "start", "then": "컴퓨터 꺼줘"}
    assert r("다운로드 끝나면 알려줘")["args"] == {"op": "start"}


def test_purpose_clause_dropped(cfg):
    assert drop_leave("영화 보게 불 꺼줘") == "불 꺼줘"
    assert drop_leave("영화 볼 거니까 거실 불 어둡게 해줘") == "거실 불 어둡게 해줘"
    assert drop_leave("메모해줘 영화 보게 불 꺼") == "메모해줘 영화 보게 불 꺼"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    h = VHome()
    j.registry.add(h)
    j.handle("영화 볼 거니까 거실 불 어둡게 해줘")   # 전에는 '영화 볼 거니까 거실 불'이라는 기기를 찾았음
    assert h.calls == [("거실 불", "brightness_step", -20)]
    j.close()
