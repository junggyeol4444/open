"""172: '할 일에 우유 사기 추가 내일까지', '할 일에 보고서 쓰기 넣어줘 12월 31일까지'도 이름에 '추가'·'넣어줘'가 남지 않음. 할 일 말 175개는 tests/tools/todo_fuzz.py."""
from jarvis.app import Jarvis


def test_todo_verb_before_due(cfg):
    for t, name in (("할 일에 우유 사기 추가 내일까지", "우유 사기"), ("할 일에 보고서 쓰기 넣어줘 12월 31일까지", "보고서 쓰기"),
                    ("투두에 택배 보내기 추가해줘 금요일까지", "택배 보내기")):
        j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
        before = {r[0] for r in j.memory.todos()}
        j.handle(t)
        rows = [r for r in j.memory.todos() if r[0] not in before]
        assert rows and rows[0][1] == name and rows[0][2], (t, rows)
        j.close()
