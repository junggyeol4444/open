"""158: '1부터 100까지 합' (언어 모델 없이), 비밀번호는 만들어 주지 않음 (대화 기록에 남아서)."""
from jarvis.mind.calc import calculate
from jarvis.mind.understand import rule_understand as r


def test_range_sum():
    assert calculate("1부터 10까지 더하면")[1] == 55
    assert calculate("1부터 100까지 합")[1] == 5050
    assert calculate("10부터 1까지 다 더하면")[1] == 55
    assert r("1부터 100까지 합")["intent"] == "calc"


def test_no_password_generation():
    for t in ("비밀번호 만들어줘", "랜덤 비밀번호 16자리 만들어", "비번 하나 추천해줘"):
        u = r(t)
        assert u["intent"] == "notyet" and "만들어 드리지 않아요" in u["args"]["say"], (t, u)


def test_howto_search_vs_device_help():
    assert r("엑셀 vlookup 쓰는 법")["args"] == {"query": "엑셀 vlookup 쓰는 법", "site": "네이버"}
    assert r("비밀번호 바꾸는 법 알려줘")["intent"] == "search_web"
    assert r("거실 불 켜는 법")["intent"] == "notyet"   # 집 기기는 그냥 말하라고 안내
    assert r("어떻게 꺼?")["intent"] == "notyet"


def test_jarvis_feature_howto(cfg):
    from jarvis.app import Jarvis

    assert r("메일 보내는 법")["args"] == {"topic": "메일"}
    assert r("타이머 맞추는 법 알려줘")["args"] == {"topic": "알람"}
    assert r("루틴 만드는 방법")["args"] == {"topic": "루틴"}
    j = Jarvis(cfg, register_parts=False)
    out = j.handle("일정 추가하는 법")
    assert out.startswith("일정은 이렇게") and "치과 일정 추가" in out, out
    j.close()


def test_howto_discord_mc_not_searched(cfg):
    from jarvis.app import Jarvis

    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or False)
    assert j.handle("마크 서버에 공지 보내는 법").startswith("마크 서버는 이렇게")
    assert j.handle("디스코드에 공지 보내는 법").startswith("디스코드는 이렇게")
    assert not asked
    j.close()
