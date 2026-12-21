"""마크 플러그인 빌드·올리기, 화면 글자 번역."""

import os
import subprocess
import time

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part


def _project(tmp_path):
    proj = tmp_path / "TowerCore"
    (proj / "build" / "libs").mkdir(parents=True)
    (proj / ("gradlew.bat" if os.name == "nt" else "gradlew")).write_text("x")
    return proj


def test_plugin_build_and_deploy(cfg, tmp_path):
    proj = _project(tmp_path)
    plugins = tmp_path / "server" / "plugins"
    plugins.mkdir(parents=True)
    (plugins / "TowerCore-1.0.jar").write_bytes(b"old")
    (plugins / "Other-2.0.jar").write_bytes(b"other")
    asked, ran = [], []

    def run(cmd, cwd=None, **kw):
        ran.append((cmd, cwd))
        libs = proj / "build" / "libs"
        (libs / "TowerCore-1.1-sources.jar").write_bytes(b"s")
        (libs / "TowerCore-1.1.jar").write_bytes(b"new")
        return subprocess.CompletedProcess(cmd, 0, "BUILD SUCCESSFUL in 3s", "")

    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or True)
    j.thinker.plugin_run = run
    cfg.connect.mc_plugins_dir = str(plugins)
    out = j.handle(f"{proj} 플러그인 빌드해서 서버에 올려줘")
    assert "빌드 성공" in out and "TowerCore-1.1.jar" in out and "다시 켜야" in out, out
    assert ran[0][1] == str(proj) and ran[0][0][-1] == "build"
    assert len(asked) == 2 and "빌드할까요" in asked[0] and "지우지 않고" in asked[1]
    assert (plugins / "TowerCore-1.1.jar").read_bytes() == b"new"
    assert not (plugins / "TowerCore-1.0.jar").exists() and (plugins / "Other-2.0.jar").exists()
    backups = list((cfg.data_dir / "plugin_backups").rglob("TowerCore-1.0.jar"))
    assert backups and backups[0].read_bytes() == b"old"
    assert cfg.connect.plugin_project == str(proj)   # 폴더 기억
    j.close()


def test_plugin_build_failure_shows_errors(cfg, tmp_path):
    proj = _project(tmp_path)

    def run(cmd, cwd=None, **kw):
        err = "> Task :compileJava FAILED\nsrc/main/java/a/Main.java:12: error: cannot find symbol\nFAILURE: Build failed"
        return subprocess.CompletedProcess(cmd, 1, "", err)

    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.thinker.plugin_run = run
    out = j.handle(f"{proj} 플러그인 빌드해줘")
    assert "실패" in out and "Main.java:12" in out
    j.close()


def test_plugin_declined_runs_nothing(cfg, tmp_path):
    proj = _project(tmp_path)
    ran = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: False)
    j.thinker.plugin_run = lambda *a, **k: ran.append(a)
    assert "빌드하지 않았어요" in j.handle(f"{proj} 플러그인 빌드해줘") and ran == []
    j.close()


def test_find_jar_prefers_newest():
    import tempfile
    from pathlib import Path

    from jarvis.mind.plugin import find_jar

    with tempfile.TemporaryDirectory() as d:
        libs = Path(d) / "build" / "libs"
        libs.mkdir(parents=True)
        (libs / "a-1.0.jar").write_bytes(b"x")
        os.utime(libs / "a-1.0.jar", (time.time() - 100,) * 2)
        (libs / "a-1.1-all.jar").write_bytes(b"xx")
        (libs / "a-1.1-javadoc.jar").write_bytes(b"x")
        assert find_jar(Path(d)).name == "a-1.1-all.jar"


class TrLang(Part):
    kind = Kind.LANGUAGE
    name = "tr"
    needs = Needs(1, 0)
    seen = {}

    def _call(self, mode, text="", context="", **kw):
        if mode == "understand":
            return {"intent": "chat", "goal": text, "topic": "", "args": {}, "feedback": 0}
        TrLang.seen = {"text": text, "context": context}
        return "새 게임 / 계속하기"


def test_screen_translate(cfg, monkeypatch):
    import numpy as np

    from jarvis.parts.ocr import PaddleOcrReader
    from jarvis.parts.screen import ScreenWatcher, UiElement

    class W(ScreenWatcher):
        def available(self):
            return True

        def _start(self):
            pass

        def _stop(self):
            pass

        def grab_full(self):
            return np.zeros((10, 10, 3), dtype=np.uint8), (0, 0)

    class O(PaddleOcrReader):
        def available(self):
            return True

        def _start(self):
            pass

        def _stop(self):
            pass

        def _call(self, image, offset=(0, 0)):
            return [UiElement(1, "Text", "New Game", (0, 0, 1, 1)), UiElement(2, "Text", "Continue", (0, 0, 1, 1))]

    j = Jarvis(cfg, register_parts=False)
    j.registry.add(W(cfg))
    j.registry.add(O(cfg))
    j.registry.add(TrLang(None))
    out = j.handle("화면 번역해줘")
    assert out.startswith("새 게임") and "New Game" in TrLang.seen["context"] and "지어내지" not in TrLang.seen["text"]
    j.close()
