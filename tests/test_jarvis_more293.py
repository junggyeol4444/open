"""275묶음: '마크 키프인벤 켜'·'마크 pvp 꺼'·'마크 낮밤 고정'은 게임 규칙 명령 (보내기 전에 물음).
전에는 '마크 키프인벤' 앱을 열거나 '마크 pvp' 앱을 닫으려 했음. 규칙 이름은 1.21.11 부터 바뀐 이름 (minecraft:keep_inventory 등, Paper 26.x 대상)."""
from jarvis.mind.understand import rule_understand as r
from jarvis.remote.rcon import is_read_only


def test_gamerules():
    assert r("마크 키프인벤 켜")["args"]["cmd"] == "gamerule minecraft:keep_inventory true"
    assert r("마크 pvp 꺼")["args"]["cmd"] == "gamerule minecraft:pvp false"
    assert r("마크 낮밤 고정")["args"]["cmd"] == "gamerule minecraft:advance_time false"
    assert r("마크 몹 스폰 꺼")["args"]["cmd"] == "gamerule minecraft:spawn_mobs false"
    assert not is_read_only("gamerule minecraft:keep_inventory true")   # 바꾸는 명령은 먼저 물음
    assert r("마크 켜")["intent"] == "act"
