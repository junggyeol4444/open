"""212묶음: 'pdf로 저장'은 인쇄 창(Ctrl+P)을 엶 (전에는 대화). '방금 스샷 어디 있어'는 저장한 화면 목록과 저장하는 곳 (전에는 대화).
'이거 번역해'는 복사해 둔 글을 번역 (전에는 대화). '마지막 채팅'은 방송 채팅 최근 것. '지금 뭐 켜져 있어'는 열린 창 목록.
집 기기를 두고 묻는 말('불 끄는 게 낫나', '에어컨 켜 놨었나', '켜진 불 뭐야')은 켜거나 끄지 않음 (전에는 34개가 켜거나 껐음, tests/tools/home_question_sweep.py)."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_words():
    assert r("pdf로 저장")["args"]["key"] == "ctrl+p"
    assert r("방금 스샷 어디 있어")["args"]["op"] == "find"
    assert r("이거 번역해")["intent"] == "clipboard"


def test_snapshot_where_runs(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    out = j.handle("방금 스샷 어디 있어")
    assert "snapshots" in out and "Win+Shift+S" in out, out
    j.close()


def test_last_chat():
    assert r("마지막 채팅")["intent"] == "stream_chat"   # 전에는 대화
    assert r("방금 채팅 뭐라고 했어")["args"] == {"op": "recent"}


def test_what_is_running():
    for p in ("지금 뭐 켜져 있어", "켜진 프로그램", "뭐 실행 중이야", "크롬 몇 개 켜져 있어"):
        assert r(p)["intent"] == "window_list", p   # 전에는 대화
    assert r("불 몇 개 켜져 있어")["intent"] != "window_list"


def test_home_questions_do_not_act():
    assert r("에어컨 켜 놨었나")["args"] == {"op": "state", "device": "에어컨"}   # 전에는 켰음
    assert r("켜진 불 뭐야")["args"]["op"] == "list"
    for p in ("불 끄는 게 낫나", "에어컨 켜고 잘까", "선풍기 몇 시에 꺼져", "불 끄면 전기세 얼마나 아껴"):
        g = r(p)
        assert not (g["intent"] == "home" and g["args"].get("op") == "act"), p
    assert r("불 꺼")["args"]["action"] == "off" and r("에어컨 켜줄래?")["args"]["action"] == "on"


def test_pc_guess_does_not_act():
    for p in ("컴퓨터 꺼 놨었나", "방송 켜는 게 나을까", "컴퓨터 끄고 잘까", "메일 보냈나"):
        assert r(p)["intent"] == "notyet", p   # '컴퓨터 꺼 놨었나'는 전에 컴퓨터를 끄려 했음
