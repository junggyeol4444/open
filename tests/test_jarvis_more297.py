"""279묶음: '방화벽 꺼'·'백신 꺼줘'는 하지 않음 (보안을 낮추는 일, 전에는 '방화벽' 앱을 닫으려 했음).
'바이러스 검사해'·'vpn 켜'는 윈도우 보안·VPN 설정 화면만 엶 (Microsoft 문서 표의 주소), '공유기 재시작'은 못 한다고 말함."""
from jarvis.mind.understand import rule_understand as r


def test_security():
    for p in ("방화벽 꺼", "백신 꺼줘", "디펜더 해제"):
        assert r(p)["intent"] == "notyet", p
    assert r("바이러스 검사해")["args"]["page"] == "windowsdefender"
    assert r("vpn 꺼")["args"]["page"] == "network-vpn"
    assert r("공유기 재시작")["intent"] == "notyet"
