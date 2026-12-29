"""264묶음: '더 크게 말해'(목소리 크기만은 못 바꾼다고, 소리 키우는 말을 알려 줌), '이름 바꿔 프라이데이'(호출어 바꾸기는 못 한다고). 전에는 대화."""
from jarvis.mind.understand import rule_understand as r


def test_voice_size_and_name():
    assert "소리 키워" in r("더 크게 말해")["args"]["say"]
    assert "소리 줄여" in r("조용히 말해")["args"]["say"]
    assert r("이름 바꿔 프라이데이")["intent"] == "notyet"
    assert "파일 이름" in r("파일 이름 바꿔")["args"]["say"]
