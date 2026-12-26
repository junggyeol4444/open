"""설명서(README) 표의 예시 말을 전부 가짜 부품(집 기기·메일)으로 돌려 보고, 오류 글이 나오거나 멈추는 말을 찾는다.

    python tests/tools/readme_sweep.py          (묻는 일은 '네'로)
    python tests/tools/readme_sweep.py --no     (묻는 일은 '아니'로)

실제 PC·계정은 건드리지 않음 (자비스 집은 임시 폴더, 집 기기·메일은 가짜, 주소 열기는 하지 않음).
"""
import contextlib
import io
import pathlib
import re
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from jarvis.app import Jarvis  # noqa: E402
from jarvis.config import Config  # noqa: E402
from tests.fakemail import RMail  # noqa: E402
from tests.test_jarvis_more52 import VHome  # noqa: E402


def main() -> int:
    yes = "--no" not in sys.argv
    root = pathlib.Path(__file__).resolve().parents[2]
    s = (root / "README.md").read_text(encoding="utf-8")
    phr = []
    for line in s.splitlines():
        if line.startswith('| "'):
            phr += re.findall(r'"([^"]{2,60})"', line.split("|")[1])
    phr = list(dict.fromkeys(phr))
    c = Config(home=pathlib.Path(tempfile.mkdtemp()) / "home")
    c.parts.ollama_url = "http://127.0.0.1:9"
    c.proactive.think_minutes = 0
    c.parts.overlay = False
    c.connect.highlight_hotkey = ""
    j = Jarvis(c, register_parts=False, ask=lambda q: yes)
    j.thinker.home_dir = __import__("pathlib").Path(__import__("tempfile").mkdtemp())   # 진짜 바탕 화면·문서에 폴더를 만들지 않게
    j.registry.add(VHome())
    j.registry.add(RMail())
    j.thinker.open_url = lambda u: None
    bad = []
    for p in phr:
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                out = str(j.handle(p))
            if re.search(r"(Traceback|NoneType|KeyError|object has no|오류가 났)", out):
                bad.append((p, out[:200]))
        except Exception as e:  # noqa: BLE001
            bad.append((p, "예외 " + repr(e)[:200]))
    j.close()
    for b in bad:
        print("문제:", b)
    print(f"예시 말 {len(phr)}개, 문제 {len(bad)}개")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
