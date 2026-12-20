"""윈도우 + Ollama(언어 부품)까지 붙인 실제 확인. CI 에서 Ollama 를 띄우고 qwen3:0.6b 로 돌린다.
JARVIS_OLLAMA_TEST=1 일 때만 돈다."""

import os
import sys
import time

import pytest

from jarvis.config import Config

pytestmark = pytest.mark.skipif(
    os.environ.get("JARVIS_OLLAMA_TEST") != "1", reason="Ollama 확인은 CI 에서만 (JARVIS_OLLAMA_TEST=1)"
)


@pytest.fixture
def jcfg(tmp_path):
    c = Config(home=tmp_path / "home")
    c.parts.language_model = os.environ.get("JARVIS_LANGUAGE_MODEL", c.parts.language_model)
    print("언어 모델:", c.parts.language_model)
    return c


def test_language_part_understands(jcfg):
    from jarvis.parts.language import INTENTS, OllamaLanguage

    lang = OllamaLanguage(jcfg)
    assert lang.available()
    u = lang.call(mode="understand", text="오늘 서울 날씨 검색해줘")
    assert u["intent"] in INTENTS
    print("이해 결과:", u)


def test_chat_answers_with_memory(jcfg):
    from jarvis.app import Jarvis

    j = Jarvis(jcfg)
    j.handle("이거 기억해 내 그래픽카드는 3080 Ti")
    reply = j.handle("안녕, 너는 누구야?")
    print("대화:", reply)
    assert reply and "꺼져 있어요" not in reply
    j.close()


def test_write_code_end_to_end(jcfg):
    from jarvis.app import Jarvis

    j = Jarvis(jcfg)
    out = j.handle("1부터 10까지 더한 값을 출력하는 파이썬 코드 짜줘")
    print("코드 쓰기:", out)
    ep = j.memory.get(j.thinker.last_action_episode)
    assert ep.action == "write_code"
    assert "55" in out, out
    j.close()


@pytest.mark.skipif(sys.platform != "win32", reason="윈도우 전용")
def test_agent_decides_on_notepad(jcfg):
    pytest.importorskip("pywinauto")
    from pywinauto import Application

    from jarvis.app import Jarvis

    app = Application(backend="uia").start("notepad.exe")
    try:
        time.sleep(2)
        app.top_window().set_focus()
        j = Jarvis(jcfg)
        view, elements = j.thinker.agent.observe()
        assert elements, view
        from jarvis.core.part import Kind

        d = j.registry.get(Kind.LANGUAGE).call(mode="decide", text="메모장에 hello 라고 입력해", context=view)
        print("다음 걸음:", d)
        assert d.get("do") in {"click", "double_click", "type", "key", "hotkey", "scroll", "open_app", "open_url", "wait", "done", "fail"}
        u = j.guard.measure()
        print(f"측정: 자비스+Ollama 램 {u.ram_mb:.0f}MB")
        j.close()
    finally:
        app.kill()
