"""287묶음: '내일 할 일 보여줘'는 기한이 내일인 것만 (전에는 남은 일 전부), '2번 할 일 내일로'는 기한 바꾸기 (전에는 목록만),
'지운 할 일 보여줘'는 뺀 일 목록, '할 일 몇 개 끝냈어'·'완료한 할 일'은 끝낸 일 (전에는 남은 일이나 대화)."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_todo_words():
    assert r("내일 할 일 보여줘")["args"]["day"] == "내일"
    assert "day" not in r("오늘 할 일")["args"]
    assert r("2번 할 일 내일로")["args"] == {"op": "set_due", "number": 2, "name": "", "when": "내일"}
    assert r("지운 할 일 보여줘")["args"]["dropped"] is True
    assert r("할 일 몇 개 끝냈어")["args"]["all"] is True


def test_todo_day_e2e(cfg):
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.handle("할 일 추가 우유 사기")
    j.handle("내일까지 보고서 할 일 추가")
    out = j.handle("내일 할 일 보여줘")
    assert "보고서" in out and "우유" not in out and "기한 없는 할 일 1개" in out, out
    j.handle("할 일 보여줘")
    j.handle("1번 할 일 지워")
    assert "뺀 할 일 1개" in j.handle("지운 할 일 보여줘")
    j.close()
