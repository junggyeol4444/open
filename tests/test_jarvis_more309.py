"""319~326묶음: '치킨 시켜'·'영화 예매해'는 하지 않음, '파파고·인스타·유튜브 스튜디오 열어'는 누리집, '택배 언제 와'·'쿠팡 주문 조회'는 메일 보기,
'어제 날씨'는 못 한다고 말함 (전에는 '어제'라는 곳을 찾았음), '메일로 뭐 할 수 있어'는 도움말 (전에는 메일을 읽었음),
'자비스 다시 시작'은 컴퓨터를 다시 시작하지 않음."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_routes():
    for p in ("치킨 시켜", "영화 예매해", "KTX 표 끊어"):
        assert r(p)["intent"] == "notyet", p
    assert r("에어컨 작동시켜")["intent"] == "home"
    assert r("파파고 열어")["args"]["url"] == "https://papago.naver.com"
    assert r("유튜브 스튜디오 열어")["args"]["url"] == "https://studio.youtube.com"
    assert r("인스타 열어")["args"]["url"] == "https://www.instagram.com"
    assert r("택배 언제 와")["args"] == {"op": "search", "query": "배송"}
    assert r("쿠팡 주문 조회")["args"]["name"] == "쿠팡"
    x = r("어제 날씨")
    assert x["intent"] == "notyet" and "지난 날씨" in x["args"]["say"]
    assert r("내일 날씨")["intent"] == "weather"
    assert r("메일로 뭐 할 수 있어")["args"] == {"topic": "메일"}
    assert r("자비스 다시 시작")["args"].get("op") != "restart"
    assert r("컴퓨터 다시 시작")["args"]["op"] == "restart"


def test_jarvis_restart_e2e(cfg):
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: (_ for _ in ()).throw(AssertionError("컴퓨터 다시 시작을 묻지 않아야 함")))
    out = j.handle("자비스 다시 시작")
    assert "run.bat" in out, out
    assert "메일" in j.handle("메일로 뭐 할 수 있어")
    j.close()
