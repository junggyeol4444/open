"""277묶음: '유튜브 업로드'·'썸네일 만들어'·'클립 편집'은 못 한다고 말함 (전에는 대화), '녹화 파일 어디'는 OBS 녹화 폴더 (전에는 '녹화' 이름의 파일을 찾았음)."""
from jarvis.mind.understand import rule_understand as r


def test_video_work():
    for p in ("유튜브 업로드", "썸네일 만들어", "자막 만들어", "클립 편집"):
        assert r(p)["intent"] == "notyet", p
    assert r("녹화 파일 어디")["args"] == {"op": "record_dir"}
    assert r("쇼츠 만들어")["intent"] == "highlight"
    assert r("유튜브 틀어")["intent"] == "act"
