"""178묶음: 앞에 붙는 부르는 말·군말. 시험 도구 tests/tools/lead_word_sweep.py (228개 말, 고치기 전 143개가 틀림).
'야 불 꺼'는 '야 불'이라는 기기를, '야 꺼'는 '야'라는 프로그램을 찾았음."""
from jarvis.mind.understand import rule_understand as r


def test_lead_words_dropped():
    assert r("야 불 꺼")["args"]["device"] == "불"
    assert r("헤이 자비스 에어컨 켜")["args"]["device"] == "에어컨"
    assert r("음... 5분 타이머")["args"] == {"op": "add", "seconds": 300, "label": ""}
    assert r("그 거실 불 켜줘")["args"]["device"] == "거실 불"
    assert r("저기요 크롬 닫아")["args"] == {"op": "close_app", "target": "크롬"}   # 닫기는 늘 먼저 물음


def test_vague_close_not_app():
    for p in ("야 꺼", "그 거 꺼", "이 거 닫아"):
        assert r(p)["intent"] != "system", p
    assert r("그 파일 실행해줘")["intent"] != "act"
