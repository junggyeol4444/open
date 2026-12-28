"""186묶음: 화면·파일 말. '전체 화면 캡처해'·'화면 캡처해 보스전'에 '전체 해'·'해' 같은 메모가 붙지 않음.
'이 창만 캡처'는 아직 못 한다고 말하고 '부분 캡처'를 알려 줌 (전에는 그냥 대화). 'png를 jpg로'는 파일 이름을 물음 (전에는 그냥 대화).
'어제 받은 사진'·'오늘 저장한 pdf'는 파일 찾기 (전에는 그냥 대화)."""
from jarvis.mind.understand import rule_understand as r


def test_capture_notes():
    assert r("전체 화면 캡처해")["args"] == {"op": "save", "note": ""}
    assert r("화면 캡처해 보스전")["args"]["note"] == "보스전"
    assert r("온도 화면 캡처")["args"]["note"] == "온도"
    x = r("이 창만 캡처")
    assert x["intent"] == "notyet" and "부분 캡처" in x["args"]["say"]


def test_file_words():
    assert r("png를 jpg로")["intent"] == "notyet"
    a = r("어제 받은 사진")["args"]
    assert a["op"] == "find" and a["days"] == 2 and "jpg" in a["exts"]
    assert r("오늘 저장한 pdf")["args"]["exts"] == ["pdf"]
