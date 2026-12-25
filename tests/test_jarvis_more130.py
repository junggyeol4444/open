"""86묶음: 마크 서버 킥·밴·밴 풀기·화이트리스트·오피 (보내기 전에 늘 물음), 시각 붙인 공지·묻는 말은 보내지 않음."""
import pytest

from jarvis.app import Jarvis
from jarvis.connect.secrets import SecretStore
from jarvis.mind.understand import rule_understand as r
from tests.test_jarvis_more29 import FakeRcon


@pytest.mark.parametrize("t,cmd", [("마크 서버에서 steve 킥해", "kick steve"), ("마크 서버 steve 밴해", "ban steve"), ("마크 서버 steve 밴 풀어줘", "pardon steve"),
                                   ("마크 서버 화이트리스트에 steve 추가해", "whitelist add steve"), ("마크 서버 steve 오피 줘", "op steve"), ("마크 서버 steve 오피 빼", "deop steve")])
def test_cmds(t, cmd):
    assert r(t)["args"].get("cmd") == cmd, t   # 전에는 서버 상태만 봤음


@pytest.mark.parametrize("t", ["10분 뒤에 마크 서버에 공지 보내 점검", "마크 서버 날씨 맑게 해도 돼?", "마크 서버 steve 킥할까?", "마크 서버 steve 킥하지 마"])
def test_not_sent(t):
    assert r(t)["intent"] == "notyet", t   # 처음 둘은 전에 바로 보냈음


def test_kick_asks(cfg):
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or False)
    SecretStore(cfg.data_dir).set("mc:rcon", "pw")
    rc = FakeRcon()
    j.thinker.rcon_factory = lambda h, p, pw: rc
    out = j.handle("마크 서버 steve 밴해")
    assert "보내지 않았어요" in out and rc.sent == [] and "/ban steve" in asked[-1]
    j.close()
