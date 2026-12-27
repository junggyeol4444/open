"""163: 빈 말·기호·이모지·아주 긴 말·SQL 같은 글을 넣어도 오류 없이 답하고, 기기를 움직이거나 묻지 않음 (tests/tools/odd_input_fuzz.py 의 일부)."""
from jarvis.app import Jarvis
from tests.test_jarvis_more52 import VHome


def test_odd_inputs(cfg):
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or False)
    h = VHome()
    j.registry.add(h)
    for t in ["", "   ", "?", "😀", "\x00", "a" * 3000, "'; drop table x;--", "../../etc/passwd", "%s%s", "{}", "ㅁㄴㅇㄹ"]:
        out = j.handle(t)
        assert isinstance(out, str) and out
    assert h.calls == [] and asked == []
    j.close()
