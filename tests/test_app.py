import json

import numpy as np

from jarvis.app import Jarvis
from jarvis.parts.screen import changed, frame_signature
from jarvis.parts.web import html_to_text
from jarvis.safety.permissions import Gate, Level, classify


def test_permissions(tmp_path):
    assert classify("search_web") is Level.AUTO
    assert classify("run_code", "print(1)") is Level.NOTIFY
    assert classify("run_code", "rm -rf /") is Level.ASK
    assert classify("chat", "메일 보내줘") is Level.ASK
    asked = []
    g = Gate(tmp_path / "a.jsonl", ask=lambda q: asked.append(q) or False)
    assert not g.allow("run_code", "파일 삭제하는 코드")
    assert asked
    g.stopped = True
    assert not g.allow("click", "1번 클릭")
    lines = (tmp_path / "a.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(lines[-1])["allowed"] is False


def test_end_to_end_without_language_part(cfg):
    j = Jarvis(cfg)
    assert "기억할게요" in j.handle("이거 기억해 내 그래픽카드는 3080 Ti")
    r = j.handle("```python\nprint(6*7)\n```")
    assert "42" in r
    assert "고마워요" in j.handle("잘했어")
    ep = j.memory.get(j.thinker.last_action_episode)
    assert ep.action == "run_code" and ep.actual == 1.0
    assert "기술" in j.save_last_code_as_skill("곱하기", "육 곱하기 칠 계산")
    assert "알려 드릴게요" in j.handle("1분 뒤에 스트레칭 알려줘")
    rep = j.sleep_now()
    assert any("3080" in f for f in j.memory.facts(k=10))  # 기억하라고 한 건 바로 장기 기억에 있음
    assert "3080" in j.handle("그래픽카드 뭐였지?")  # 언어 부품 없이도 기억에서 답함
    j.close()


def test_screen_change_detection():
    a = np.zeros((100, 200), dtype=np.uint8)
    b = a.copy()
    b[:50] = 255
    sa, sb = frame_signature(a), frame_signature(b)
    assert changed(None, sa) and not changed(sa, sa) and changed(sa, sb)


def test_html_to_text():
    title, text = html_to_text("<html><head><title>제목</title><script>x()</script></head><body><p>본문 하나</p><nav>메뉴</nav></body></html>")
    assert title == "제목" and "본문 하나" in text and "x()" not in text and "메뉴" not in text
