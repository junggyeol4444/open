"""343~350묶음: '올해 몇 년이야', '다음 주 금요일 며칠', '새해 복 많이 받아' (언어 부품 없이),
'디스코드 음소거'는 누를 키만 알려 줌 (디스코드 도움말: Ctrl+Shift+M·Ctrl+Shift+D, 전에는 디스코드 글을 읽었음),
'디스코드 누가 접속해 있어'는 못 한다고 말함, '채팅 읽지 마'는 읽어 주기를 끔 (전에는 '하지 않을게요'만 했음), '방금 장면 저장'은 리플레이 저장."""
from jarvis.app import Jarvis
from jarvis.mind.datecalc import answer
from jarvis.mind.understand import rule_understand as r


def test_routes():
    assert r("올해 몇 년이야")["intent"] == "clock"
    assert r("다음 주 금요일 며칠")["intent"] == "date_calc"
    assert answer("다음 주 금요일 며칠") is not None
    x = r("디스코드 음소거")
    assert x["intent"] == "notyet" and "Ctrl+Shift+M" in x["args"]["say"]
    assert "Ctrl+Shift+D" in r("디스코드 헤드셋 음소거")["args"]["say"]
    assert r("디스코드 꺼")["args"]["op"] == "close_app"
    assert r("디스코드 켜")["args"]["op"] == "open_app"
    assert r("디스코드 누가 접속해 있어")["intent"] == "notyet"
    assert r("채팅 읽지 마")["args"] == {"op": "read_off", "what": "chat"}
    assert r("방금 장면 저장")["args"] == {"op": "save_replay"}


def test_new_year_small_talk(cfg):
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "새해 복 많이 받으세요" in j.handle("새해 복 많이 받아")
    assert "새해 복 많이 받으세요" in j.handle("해피 뉴이어")
    j.close()
