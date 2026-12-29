"""229묶음: '파이썬 실행해 print(1)'은 격리 폴더에서 실행 (전에는 대화), 'gradle 빌드'는 플러그인 빌드,
'깃 상태'·'git pull'·'커밋해'는 git 명령을 하지 않는다고 말함 (전에는 대화)."""
from jarvis.mind.understand import rule_understand as r


def test_words():
    assert r("파이썬 실행해 print(1)")["args"] == {"code": "print(1)"}
    assert r('코드 실행해 print("Hi")')["args"]["code"] == 'print("Hi")'   # 대문자 그대로
    assert r("파이썬 실행해줘")["intent"] != "run_code"
    assert r("gradle 빌드")["args"] == {"op": "build", "folder": ""}
    for p in ("깃 상태", "git pull", "커밋해"):
        assert r(p)["intent"] == "notyet", p
