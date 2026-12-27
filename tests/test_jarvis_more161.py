"""161: 할 일 이름에 기한 말이 남지 않음 ('우유 사기 내일까지' → '우유 사기'), '할 일에 보고서 쓰기 넣어줘 금요일까지'는 넣기 (기한 바꾸기 아님)."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_todo_add_with_trailing_due(cfg):
    assert r("할 일에 보고서 쓰기 넣어줘 금요일까지")["args"]["op"] == "add"
    assert r("보고서 쓰기 할 일 월요일까지로 바꿔")["args"]["op"] == "set_due"
    cfg.parts.ollama_url = "http://127.0.0.1:9"
    j = Jarvis(cfg, register_parts=False)
    assert j.handle("할 일 추가 우유 사기 내일까지").startswith("할 일에 넣었어요: 우유 사기 (기한")
    assert j.handle("할 일에 보고서 쓰기 넣어줘 금요일까지").startswith("할 일에 넣었어요: 보고서 쓰기 (기한")
    assert j.handle("금요일까지 기획서 할 일에 추가").startswith("할 일에 넣었어요: 기획서 (기한")
    out = j.handle("할 일 뭐 있어")
    assert "내일까지" not in out and "넣어줘" not in out, out
    j.close()
