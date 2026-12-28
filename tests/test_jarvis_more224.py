"""182묶음: 방송 말. '씬 게임으로 바꿔'·'게임 씬으로'·'잠깐 자리 비움 화면'은 OBS 장면 바꾸기 (전에는 그냥 대화이거나 화면을 읽었음).
'데스크톱 소리 꺼'는 OBS 데스크톱 오디오만 (전에는 컴퓨터 전체 소리를 껐음). '하이라이트 저장'에 '저장'이라는 메모가 붙지 않음."""
from jarvis.mind.understand import rule_understand as r


def test_scene_words():
    assert r("씬 게임으로 바꿔")["args"] == {"op": "scene", "name": "게임"}
    assert r("게임 씬으로")["args"] == {"op": "scene", "name": "게임"}
    assert r("잠깐 자리 비움 화면")["args"] == {"op": "scene", "name": "자리 비움"}
    assert r("무슨 씬으로 할까")["intent"] != "obs"


def test_desktop_audio_is_obs():
    assert r("데스크톱 소리 꺼")["args"] == {"op": "mute", "input": "데스크톱 오디오", "want": "off"}
    assert r("데스크탑 오디오 켜")["args"]["want"] == "on"
    assert r("소리 꺼")["args"] == {"op": "mute"}   # 그냥 '소리 꺼'는 컴퓨터 소리


def test_highlight_note():
    assert r("하이라이트 저장")["args"] == {"op": "mark", "note": ""}
    assert r("지금 하이라이트 표시해 보스 잡음")["args"]["note"] == "보스 잡음"
