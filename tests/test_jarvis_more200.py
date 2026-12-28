"""158묶음: 마크 서버 말 — '마크 접속자', 'steve 킥해'·'steve op 줘'(서버 이름 없이도), '게임모드 크리에이티브', '난이도 하드', '마크 서버 저장해'. 바꾸는 명령은 늘 먼저 물음."""
from jarvis.mind.understand import rule_understand as r
from jarvis.remote.rcon import is_read_only
from jarvis.safety.permissions import Level, classify


def test_routes():
    assert r("마크 접속자")["args"] == {"op": "players"}   # 전에는 그냥 대화
    assert r("steve 킥해")["args"] == {"op": "command", "cmd": "kick steve"}
    assert r("steve 밴해")["args"]["cmd"] == "ban steve"
    assert r("steve op 줘")["args"]["cmd"] == "op steve"
    assert r("steve 게임모드 크리에이티브")["args"]["cmd"] == "gamemode creative steve"   # 전에는 게임 모드(자비스 조용히) 쪽으로 갔음
    assert r("마크 난이도 하드")["args"]["cmd"] == "difficulty hard"
    assert r("마크 서버 저장해")["args"]["cmd"] == "save-all"   # 전에는 상태만 봤음
    assert r("마크 로그 보여줘")["args"] == {"op": "log"}
    assert r("메모 저장해")["intent"] != "minecraft"


def test_changing_commands_ask():
    for cmd in ("save-all", "ban steve", "op steve", "gamemode creative steve", "difficulty hard", "kick steve"):
        assert not is_read_only(cmd), cmd
    assert classify("mc_command", "x") == Level.ASK
