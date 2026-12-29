"""234묶음: '볼륨 30 그리고 불 꺼'·'유튜브 틀고 볼륨 20'은 두 가지로 나눔 (전에는 '볼륨 30 그리고 불'을 기기 이름으로 봤거나 대화)."""
from jarvis.mind.plan import looks_multi, split_rules


def test_split():
    assert split_rules("볼륨 30 그리고 불 꺼") == ["볼륨 30", "불 꺼"]
    assert looks_multi("유튜브 틀고 볼륨 20") and split_rules("유튜브 틀고 볼륨 20") == ["유튜브 틀어줘", "볼륨 20"]
    assert split_rules("밝기 50 그리고 볼륨 20") == ["밝기 50", "볼륨 20"]
