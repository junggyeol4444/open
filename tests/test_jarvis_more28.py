"""마크 플러그인 plugin.yml 점검(프로젝트), 서버 plugins 폴더 목록."""
import zipfile
from pathlib import Path

import pytest

from jarvis.app import Jarvis
from jarvis.mind import pluginyml

GOOD = """\
name: TowerCore
version: 1.2.0
main: com.example.tower.TowerCore
api-version: '1.21'
depend: [Vault]
commands:
  tower:
    aliases: [tw]
"""


def make_project(root: Path, yml: str, main_rel="com/example/tower/TowerCore.java", code='getCommand("tower"); getCommand("tw");') -> Path:
    (root / "src/main/resources").mkdir(parents=True)
    (root / "src/main/resources/plugin.yml").write_text(yml, encoding="utf-8")
    if main_rel:
        f = root / "src/main/java" / main_rel
        f.parent.mkdir(parents=True)
        f.write_text(f"class X {{ void a() {{ {code} }} }}", encoding="utf-8")
    return root


def test_good_project_has_no_problems(tmp_path):
    kind, probs = pluginyml.check_project(make_project(tmp_path / "TowerCore", GOOD))
    assert kind == "plugin.yml" and probs == []


def test_bad_project_problems(tmp_path):
    yml = "name: Tower Core!\nmain: org.bukkit.Foo\ndepend: Vault\nload: LATER\ncommands:\n  tower: {}\n"
    _, probs = pluginyml.check_project(make_project(tmp_path / "p", yml, main_rel="com/x/Main.java", code='getCommand("shop");'))
    text = "\n".join(probs)
    assert "쓸 수 없는 글자" in text and "version 이 없어요" in text and "org.bukkit." in text
    assert "depend 는 목록" in text and "load 'LATER'" in text
    assert "org.bukkit.Foo 파일이" in text
    assert 'Main.java 에서 getCommand("shop")' in text


def test_missing_and_broken_yaml(tmp_path):
    _, probs = pluginyml.check_project(tmp_path)
    assert "없어요" in probs[0]
    _, probs = pluginyml.check_project(make_project(tmp_path / "b", "name: [unclosed\n", main_rel=None))
    assert "모양이 틀림" in probs[0]


def test_placeholder_version_is_noted(tmp_path):
    _, probs = pluginyml.check_project(make_project(tmp_path / "c", GOOD.replace("1.2.0", "'${version}'")))
    assert any("${" in p for p in probs)


def jar(path: Path, name: str, body: str | None, entry="plugin.yml"):
    with zipfile.ZipFile(path / name, "w") as z:
        z.writestr("com/x/A.class", b"\x00")
        if body is not None:
            z.writestr(entry, body)


def test_server_plugins_list(tmp_path):
    d = tmp_path / "plugins"
    d.mkdir()
    jar(d, "TowerCore-1.2.0.jar", GOOD)
    jar(d, "TowerCore-1.1.0.jar", GOOD.replace("1.2.0", "1.1.0"))
    jar(d, "Mission.jar", "name: TowerMission\nversion: '0.3'\nmain: a.B\ndepend: [TowerCore, ProtocolLib]\n")
    jar(d, "Lib.jar", None)
    jar(d, "Paperish.jar", "name: Shiny\nversion: 2\nmain: a.C\ndependencies:\n  server: {}\n", entry="paper-plugin.yml")
    (d / "broken.jar").write_bytes(b"not a zip")
    out = pluginyml.server_plugins(d)
    assert out.startswith("서버 플러그인 4개, 살펴볼 것 5개:")
    assert "- TowerCore 1.2.0 (api 1.21)" in out and "- Shiny 2 [페이퍼 플러그인]" in out
    assert "이름이 같은 플러그인(towercore) jar 가 2개" in out
    assert "TowerMission 의 depend 에 적힌 ProtocolLib" in out
    assert out.count("TowerCore 의 depend 에 적힌 Vault") == 1   # 같은 이름 jar 둘이어도 한 번만
    assert "Lib.jar: 안에 plugin.yml" in out and "broken.jar" in out


@pytest.fixture
def jv(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    yield j
    j.close()


def test_handle_check_and_list(jv, cfg, tmp_path):
    proj = make_project(tmp_path / "TowerCore", GOOD, code='getCommand("nope");')
    out = jv.handle(f"{proj} 플러그인 설정 점검해줘")
    assert "살펴볼 것 1개" in out and 'getCommand("nope")' in out
    assert "살펴볼 것 1개" in jv.handle("플러그인 설정 점검해줘")   # 기억한 폴더
    yml = proj / "src/main/resources/plugin.yml"
    assert "살펴볼 것 1개" in jv.handle(f"{yml} 확인해줘")
    assert "mc_plugins_dir" in jv.handle("서버 플러그인 목록 보여줘")
    d = tmp_path / "plugins"
    d.mkdir()
    jar(d, "A.jar", "name: A\nversion: 1\nmain: a.A\n")
    cfg.connect.mc_plugins_dir = str(d)
    assert "서버 플러그인 1개:\n- A 1" in jv.handle("서버 플러그인 목록 보여줘")


def test_build_adds_yml_notes(jv, tmp_path):
    proj = make_project(tmp_path / "TowerCore", GOOD, code='getCommand("nope");')
    (proj / "gradlew").write_text("")
    (proj / "gradlew.bat").write_text("")

    class R:
        returncode, stdout, stderr = 0, "BUILD SUCCESSFUL", ""

    jv.thinker.plugin_run = lambda *a, **k: R()
    (proj / "build/libs").mkdir(parents=True)
    (proj / "build/libs/TowerCore-1.2.0.jar").write_bytes(b"x")
    out = jv.handle(f"{proj} 플러그인 빌드해줘")
    assert "빌드 성공." in out and "plugin.yml 에서 살펴볼 것" in out and "nope" in out
