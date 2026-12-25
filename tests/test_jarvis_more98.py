"""한꺼번에 바퀴(66): 설명서 예시 말 전부 돌려 보기에서 나온 것."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


def test_read_web_without_part(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    out = str(j.handle("https://example.com 요약해줘"))
    j.close()
    assert "NoneType" not in out and "부품" in out   # 전에는 'NoneType' 오류 글이 그대로 나왔음


def test_polite_variants_same_route():
    for base, v in (("확대해", "확대해요"), ("인쇄해", "인쇄해요"), ("크롬 최소화해", "크롬 최소화해요"),
                    ("바탕화면 정리해", "바탕화면 정리해요"), ("에어컨 제습으로 바꿔줘", "에어컨 제습으로 바꿔줄래?"),
                    ("좀 더 짧게 말해", "좀 더 짧게 말해요"), ("오늘 머해", "오늘 머해요"), ("팀 회의 어디서 해", "팀 회의 어디서 해요")):
        assert r(v)["intent"] == r(base)["intent"], v
