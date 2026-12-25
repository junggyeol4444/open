"""76묶음: 프로그램 열기 ('실행해줘', '띄워줘', '좀 열어'), '스팀 켜줘'는 스팀 프로그램, '그 파일 실행해줘'는 프로그램 이름이 아님."""
import pytest

from jarvis.mind.understand import rule_understand as r


@pytest.mark.parametrize("t,target", [("크롬 실행해줘", "크롬"), ("메모장 띄워줘", "메모장"), ("크롬 좀 열어", "크롬"), ("vs코드 실행", "vs코드"),
                                      ("디스코드 실행", "디스코드"), ("스팀 켜줘", "스팀")])
def test_open(t, target):
    u = r(t)
    assert u["intent"] == "act" and u["args"] == {"op": "open_app", "target": target}, t


@pytest.mark.parametrize("t", ["그 파일 실행해줘", "이 코드 실행해줘", "윈도우 업데이트 실행해줘"])
def test_not_app_names(t):
    assert r(t)["args"].get("op") != "open_app"


def test_close_discord():
    assert r("디스코드 끝내줘")["args"]["op"] == "close_app"   # 전에는 디스코드 메시지 보기로 갔음
    assert r("스팀에서 배그 켜줘")["intent"] == "steam"
