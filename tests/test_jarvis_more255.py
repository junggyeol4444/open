"""213묶음: '방금 한 말 잊어'는 방금 기억한 것을 (묻고) 숨김 (전에는 '방금 한'이 든 기억을 찾았음). '너 나 알아?'는 기억하는 것 보기, '내가 누군지 알아'는 이름 (전에는 대화). '매주 월요일 회의 알림'(시각 없이)은 9시 반복 알림 (전에는 대화). '마크 steve 킥', '마크 steve 크리로 바꿔'처럼 '마크' 뒤에 닉네임이 오는 말 (전에는 대화, 서버 명령은 보내기 전에 물음)."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_words():
    assert r("방금 한 말 잊어")["args"] == {"what": ""}
    assert r("너 나 알아?")["intent"] == "memory_view"


def test_forget_last_runs(cfg):
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: (asked.append(q), True)[1])
    j.handle("내 생일 기억해 3월 5일")
    out = j.handle("방금 한 말 잊어")
    assert "1개를 잊었어요" in out and asked, out
    j.close()


def test_weekly_reminder_noun():
    a = r("매주 월요일 회의 알림")["args"]   # 전에는 대화
    assert a["every"] == "weekly:0:09:00" and a["text"] == "회의" and a.get("default_time")
    assert r("매일 약 먹기 알림")["args"]["text"] == "약 먹기"


def test_mc_prefix_nick():
    assert r("마크 steve 킥")["args"]["cmd"] == "kick steve"   # 전에는 대화
    assert r("마크 steve 다이아 64개 줘")["args"]["cmd"] == "give steve minecraft:diamond 64"
    assert r("마크 steve 크리로 바꿔")["args"]["cmd"] == "gamemode creative steve"
    assert r("마크 steve alex한테 tp")["args"]["cmd"] == "tp steve alex"
    assert r("마크 tps")["args"]["cmd"] == "tps"


def test_mc_kick_asks(cfg):
    from jarvis.connect.secrets import SecretStore
    from tests.test_jarvis_more29 import FakeRcon

    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or False)
    SecretStore(cfg.data_dir).set("mc:rcon", "pw")
    rc = FakeRcon()
    j.thinker.rcon_factory = lambda h, p, pw: rc
    out = j.handle("마크 steve 킥")
    assert "보내지 않았어요" in out and rc.sent == [] and "/kick steve" in asked[-1], out
    for p_ in ("마크 steve 킥할까?", "마크 steve 킥하지 마"):
        assert r(p_)["intent"] == "notyet", p_
    j.close()
