"""209묶음: '크롬 소리 꺼'·'디코 소리 줄여'는 윈도우 볼륨 믹서(ms-settings:apps-volume, Microsoft 문서) 화면을 엶
(전에는 컴퓨터 전체를 음소거하거나 디스코드 메시지를 읽었음). '헤드셋으로 바꿔'·'소리 출력 바꿔'는 소리 설정 화면 (전에는 대화).
자비스가 직접 바꾸지는 않고, 열기 전에 물음."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_app_volume_words():
    for p in ("크롬 소리 꺼", "디코 소리 줄여", "디스코드 볼륨"):
        assert r(p)["args"]["page"] == "apps-volume", p
    assert r("헤드셋으로 바꿔")["args"]["page"] == "sound"
    assert r("소리 출력 바꿔")["args"]["page"] == "sound"
    assert r("소리 꺼")["args"]["op"] == "mute"
    assert r("게임 소리 키워")["intent"] == "obs"


def test_settings_page_opens(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    got = []
    j.thinker.open_url = got.append
    out = j.handle("크롬 소리 꺼")
    assert got == ["ms-settings:apps-volume"] and "프로그램별 소리" in out, out
    j.close()
