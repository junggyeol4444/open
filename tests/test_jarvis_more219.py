"""177묶음: 시킨 말 뒤에 붙은 말. 시험 도구 tests/tools/tail_word_sweep.py (216개 말, 고치기 전 104개가 틀림).
'불 꺼 제발'은 '불 꺼 제발'이라는 기기를 찾았고, '메모장 열어요'는 '메모장'을 '메모'로 봐서 못 알아들었음."""
from jarvis.mind.understand import rule_understand as r


def test_tail_words_dropped():
    assert r("불 꺼 제발")["args"]["device"] == "불"
    assert r("에어컨 26도로 해줘 빨리")["args"]["device"] == "에어컨"
    assert r("메모장 열어요")["args"] == {"op": "open_app", "target": "메모장"}
    assert r("크롬 닫아!!")["args"] == {"op": "close_app", "target": "크롬"}   # 닫기는 늘 먼저 물음
    assert r("불 꺼요?")["intent"] != "home" or r("불 꺼요?")["args"].get("op") != "act"   # 묻는 말은 그대로


def test_sequence_is_not_reason():
    # '열어서', '찾아서', '확대해서'는 이유가 아니라 차례 (176묶음에서 이유로 잘못 빼던 것)
    assert r("화면 확대해서 읽어줘")["intent"] == "read_screen"
    assert r("화면에서 로그인 찾아서 눌러줘")["intent"] == "computer_task"
