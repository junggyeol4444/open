"""마크 플러그인 plugin.yml 점검: 프로젝트 폴더(빌드 전)와 서버 plugins 폴더의 jar.

규칙은 Paper 원본 PluginDescriptionFile.loadMap 에서 확인:
- name: 꼭 있어야 하고 [A-Za-z0-9 _.-] 만 (띄어쓰기는 _ 로 바뀜)
- version, main: 꼭 있어야 함. main 은 org.bukkit. 로 시작하면 안 됨
- depend/softdepend/loadbefore: 목록이어야 함. commands: 이름별 표(맵)여야 함
- load: STARTUP 또는 POSTWORLD
JavaPlugin.getCommand 는 plugin.yml commands 에 없는 이름(별명 포함)이면 null 을 돌려줌 (그대로 쓰면 NullPointerException).
paper-plugin.yml(페이퍼 플러그인)은 의존성 적는 법이 달라서 이름·버전·main 만 봄.
"""
from __future__ import annotations

import re
import zipfile
from pathlib import Path

VALID_NAME = re.compile(r"^[A-Za-z0-9 _.\-]+$")
FILES = ("plugin.yml", "paper-plugin.yml")


def _load(text: str):
    import yaml

    return yaml.safe_load(text)


def check_desc(d, kind: str = "plugin.yml") -> list[str]:
    if not isinstance(d, dict):
        return [f"{kind} 가 이름: 값 모양이 아니에요"]
    probs = []
    name = d.get("name")
    if name is None:
        probs.append("name 이 없어요")
    elif not VALID_NAME.match(str(name)):
        probs.append(f"name '{name}' 에 쓸 수 없는 글자가 있어요 (영문·숫자·띄어쓰기·_ . - 만)")
    if d.get("version") is None:
        probs.append("version 이 없어요")
    main = d.get("main")
    if main is None:
        probs.append("main 이 없어요")
    elif str(main).startswith("org.bukkit."):
        probs.append("main 이 org.bukkit. 로 시작하면 안 돼요")
    if kind == "plugin.yml":
        for key in ("depend", "softdepend", "loadbefore"):
            v = d.get(key)
            if v is not None and (isinstance(v, (str, dict)) or not hasattr(v, "__iter__")):
                probs.append(f"{key} 는 목록이어야 해요 (예: [Vault])")
        if d.get("commands") is not None and not isinstance(d.get("commands"), dict):
            probs.append("commands 는 명령어 이름별로 적어야 해요")
        load = d.get("load")
        if load is not None and re.sub(r"\W", "", str(load)).upper() not in ("STARTUP", "POSTWORLD"):
            probs.append(f"load '{load}' 는 STARTUP 이나 POSTWORLD 만 돼요")
    return probs


def command_names(d) -> set[str]:
    out: set[str] = set()
    cmds = d.get("commands") if isinstance(d, dict) else None
    if not isinstance(cmds, dict):
        return out
    for k, v in cmds.items():
        out.add(str(k).lower())
        al = (v or {}).get("aliases") if isinstance(v, dict) else None
        if isinstance(al, str):
            out.add(al.lower())
        elif isinstance(al, list):
            out |= {str(x).lower() for x in al}
    return out


GETCMD = re.compile(r"getCommand\(\s*\"([^\"]+)\"\s*\)")


def check_project(proj: Path) -> tuple[str, list[str]]:
    """(찾은 설정 파일 이름, 문제 목록). 파일이 없으면 ('', [...])."""
    proj = Path(proj)
    res = proj / "src" / "main" / "resources"
    found = [(k, res / k) for k in FILES if (res / k).is_file()]
    if not found:
        return "", [f"{res} 에 plugin.yml 이나 paper-plugin.yml 이 없어요"]
    kind, path = found[0]
    try:
        d = _load(path.read_text(encoding="utf-8"))
    except Exception as e:   # yaml 오류
        return kind, [f"{kind} 를 읽지 못했어요 (모양이 틀림): {str(e).splitlines()[0]}"]
    probs = check_desc(d, kind)
    if not isinstance(d, dict):
        return kind, probs
    if any("${" in str(d.get(k, "")) for k in ("version", "name", "main")):
        probs.append("값에 ${...} 가 있어요. 빌드할 때 채워지는 값이면 괜찮지만, 그대로 jar 에 들어가면 안 돼요")
    main = str(d.get("main") or "")
    srcs = [proj / "src" / "main" / lang for lang in ("java", "kotlin")]
    if main and "${" not in main:
        rel = main.replace(".", "/")
        if not any((s / (rel + ext)).is_file() for s in srcs for ext in (".java", ".kt")):
            probs.append(f"main 에 적은 {main} 파일이 src/main/java 나 src/main/kotlin 에 없어요")
    known = command_names(d)
    used: dict[str, str] = {}
    for s in srcs:
        if s.is_dir():
            for f in list(s.rglob("*.java")) + list(s.rglob("*.kt")):
                try:
                    for m in GETCMD.finditer(f.read_text(encoding="utf-8", errors="replace")):
                        used.setdefault(m.group(1), f.name)
                except OSError:
                    pass
    if kind == "plugin.yml":
        for c, fn in sorted(used.items()):
            if c.lower() not in known:
                probs.append(f"{fn} 에서 getCommand(\"{c}\") 를 쓰는데 plugin.yml commands 에 없어요 (null 이 와서 NullPointerException 이 남)")
    elif used:
        probs.append("paper-plugin.yml 플러그인에서 getCommand 를 써요. onEnable 에서 부르면 예외가 나요 (페이퍼 플러그인은 명령어를 코드로 등록)")
    return kind, probs


def read_jar(jar: Path):
    """(종류, 내용) 또는 None."""
    try:
        with zipfile.ZipFile(jar) as z:
            names = set(z.namelist())
            for k in ("paper-plugin.yml", "plugin.yml"):
                if k in names:
                    return k, _load(z.read(k).decode("utf-8", errors="replace"))
    except (OSError, zipfile.BadZipFile):
        return None
    except Exception:
        return ("plugin.yml", None)
    return None


def server_plugins(plugins_dir: Path) -> str:
    plugins_dir = Path(plugins_dir)
    if not plugins_dir.is_dir():
        return f"plugins 폴더가 없어요: {plugins_dir}"
    rows, probs = [], []
    names: dict[str, list[str]] = {}
    hard: list[tuple[str, list]] = []
    for jar in sorted(plugins_dir.glob("*.jar"), key=lambda p: p.name.lower()):
        r = read_jar(jar)
        if r is None:
            probs.append(f"{jar.name}: 안에 plugin.yml 이 없거나 jar 가 깨졌어요")
            continue
        kind, d = r
        bad = check_desc(d, kind)
        if bad:
            probs.append(f"{jar.name}: " + ", ".join(bad))
            if not isinstance(d, dict) or d.get("name") is None:
                continue
        name = str(d.get("name")).replace(" ", "_")
        names.setdefault(name.lower(), []).append(jar.name)
        rows.append(f"- {name} {d.get('version', '?')}" + (f" (api {d['api-version']})" if d.get("api-version") else "")
                    + (" [페이퍼 플러그인]" if kind == "paper-plugin.yml" else ""))
        if kind == "plugin.yml" and isinstance(d.get("depend"), list):
            hard.append((name, [str(x).replace(" ", "_") for x in d["depend"]]))
        prov = d.get("provides")
        for p in prov if isinstance(prov, list) else []:
            names.setdefault(str(p).replace(" ", "_").lower(), [])
    for n, jars in names.items():
        if len(jars) > 1:
            probs.append(f"이름이 같은 플러그인({n}) jar 가 {len(jars)}개 있어요: " + ", ".join(jars))
    said = set()
    for name, deps in hard:
        miss = [x for x in deps if x.lower() not in names]
        if miss and (name, tuple(miss)) not in said:   # 같은 이름 jar 가 둘이면 한 번만
            said.add((name, tuple(miss)))
            probs.append(f"{name} 의 depend 에 적힌 {', '.join(miss)} 가 plugins 폴더에 없어요")
    head = f"서버 플러그인 {len(rows)}개" + (f", 살펴볼 것 {len(probs)}개" if probs else "")
    out = [head + ":"] + rows
    if probs:
        out += ["살펴볼 것:"] + [f"- {p}" for p in probs]
    return "\n".join(out)
