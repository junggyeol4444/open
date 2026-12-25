"""할 일·메모·장보기 말 20개가 맞는 일로 가는지 본다.

    python tests/tools/todo_fuzz.py
"""
import sys
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand as r
cases = [   # 말, 의도, args 일부
    ("할 일에 보고서 쓰기 추가해줘", "todo", {"op": "add", "text": "보고서 쓰기"}), ("할 일 추가 보고서 쓰기", "todo", {"op": "add", "text": "보고서 쓰기"}),
    ("보고서 쓰기 할 일에 넣어줘", "todo", {"op": "add", "text": "보고서 쓰기"}), ("할 일 목록에 우유 사기 적어줘", "todo", {"op": "add", "text": "우유 사기"}),
    ("투두에 운동하기 추가", "todo", {"op": "add", "text": "운동하기"}), ("할 일 보여줘", "todo", {"op": "list"}), ("오늘 할 일 뭐 있어", "todo", {"op": "list"}),
    ("보고서 쓰기 다 했어", "chat", None), ("보고서 쓰기 끝냈어", "chat", None), ("1번 할 일 완료", "todo", {"op": "done"}),
    ("메모해줘 내일 우산 챙기기", "memo", {"op": "add", "text": "내일 우산 챙기기"}), ("내일 우산 챙기기 메모해줘", "memo", {"op": "add", "text": "내일 우산 챙기기"}),
    ("메모 보여줘", "memo", {"op": "list"}), ("메모에 비밀번호 1234 적어줘", "chat", None),
    ("장보기 목록에 계란 추가", "todo", {"op": "add", "text": "장보기: 계란"}), ("장보기에 계란이랑 우유 넣어줘", "todo", {"op": "add", "text": "장보기: 계란, 장보기: 우유"}),
    ("장보기 목록 보여줘", "todo", {"op": "list"}), ("할 일 추가하지 마", "notyet", None), ("할 일 다 지워줘", "todo", {"op": "drop_all"}),
    ("할 일에 추가할까?", "notyet", None),
]
bad = []
for t, intent, want in cases:
    u = r(t); a = u["args"]
    if u["intent"] != intent or (want and any(a.get(k) != v for k, v in want.items())):
        bad.append((t, intent, want, u["intent"], a))
for b in bad: print(b)
# '보고서 쓰기 다 했어'는 말 알아듣기로는 chat, 남은 할 일 이름과 하나만 맞으면 끝낸 걸로 (thinker). 비밀번호 메모는 handle 이 먼저 막음. '다 지워줘'는 지우지 않고 빼기, 먼저 물음.
print(len(cases), "tried;", len(bad), "wrong")
