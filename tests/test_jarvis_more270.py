"""228묶음: '자주 쓰는 문구 저장 인사말 안녕하세요'(이름과 내용을 띄어 씀)는 상용구 저장, '내 이메일 주소 붙여넣어'는 상용구 붙여넣기 (없으면 저장하는 법, 전에는 메일 목록),
'방금 복사한 거 몇 글자'는 글자 수, '이거 요약해'·'이거 영어로'는 복사해 둔 글로 (모두 전에는 대화). 비밀번호는 상용구로도 저장하지 않음."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_words():
    assert r("자주 쓰는 문구 저장 인사말 안녕하세요")["args"] == {"op": "save", "name": "인사말", "body": "안녕하세요"}
    assert r("내 이메일 주소 붙여넣어")["args"] == {"op": "paste", "name": "내 이메일 주소"}
    assert r("방금 복사한 거 몇 글자")["args"]["clipboard"] is True
    assert r("이거 요약해")["intent"] == "clipboard"
    assert r("이거 붙여넣어")["args"]["key"] == "ctrl+v"


def test_runs(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert "남기지 않아요" in j.handle("자주 쓰는 문구 저장 비밀번호 abcd1234")
    assert "저장했어요" in j.handle("자주 쓰는 문구 저장 인사말 안녕하세요 독고필입니다")
    out = j.handle("내 이메일 주소 붙여넣어")
    assert "문구가 없어요" in out and "상용구 저장해줘" in out, out
    j.close()
