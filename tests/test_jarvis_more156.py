"""156: 자비스가 알 수 없는 때('게임 끝나면', '렌더링 다 되면', '배터리 20% 되면')를 조건으로 건 말은 지금 하지 않음. 다운로드·회의 끝나면은 그대로."""
from jarvis.mind.understand import rule_understand as r


def test_unobservable_conditions():
    for t in ("게임 끝나면 컴퓨터 꺼", "렌더링 끝나면 알려줘", "녹화 끝나면 컴퓨터 꺼줘", "영상 다 올라가면 알려줘", "배터리 20% 되면 알려줘", "이거 끝나면 알려줘"):
        u = r(t)
        assert u["intent"] == "notyet", (t, u)
    assert "'게임'이 끝나는" in r("게임 끝나면 컴퓨터 꺼")["args"]["say"]
    assert "'녹화'가 끝나는" in r("녹화 끝나면 컴퓨터 꺼줘")["args"]["say"]


def test_supported_conditions_kept():
    assert r("다운로드 끝나면 컴퓨터 꺼줘")["intent"] != "notyet"
    assert r("회의 끝나면 불 꺼줘")["intent"] == "calendar"
    assert r("3시 되면 불 꺼줘")["intent"] == "home"
