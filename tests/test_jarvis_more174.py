"""174: 메모 내용에 '라고'·'남겨줘'가 남지 않고 ('우유 사야 한다고 메모해줘' -> '우유 사야 한다'), '회의 내용 메모해 내일 3시 발표'는 뒤까지, '택배 온다고 메모'·'X 메모 좀 해줘'·'메모에 적어줘 X'도 메모. 메모 말 50개는 tests/tools/memo_fuzz.py."""
from jarvis.mind.understand import rule_understand as r


def a(t):
    u = r(t)
    assert u["intent"] == "memo", (t, u)
    return u["args"]


def test_memo_bodies():
    assert a("우유 사야 한다고 메모해줘")["text"] == "우유 사야 한다"
    assert a("회의 내용 메모해 내일 3시 발표")["text"] == "회의 내용: 내일 3시 발표"
    assert a("이거 메모해 회의는 3시")["text"] == "회의는 3시"
    assert a("택배 온다고 메모")["text"] == "택배 온다"
    assert a("우유 사기 메모 좀 해줘")["text"] == "우유 사기"
    assert a("메모에 적어줘 우유 사기")["text"] == "우유 사기"
    assert a("메모 남겨줘 우유 사기")["text"] == "우유 사기"
    assert a("메모 보여줘")["op"] == "list"
    assert r("메모장 열어줘")["intent"] != "memo"
