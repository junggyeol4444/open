"""윈도우에서 날짜 꼴(strftime)에 한글 같은 ASCII 밖 글자를 넣으면 'locale' codec 오류가 남 (GitHub 윈도우 시험 unit 에서 6개가 이것으로 실패했음).
그래서 자비스 코드의 날짜 꼴 안에는 ASCII 만 쓴다: f"{d:%m}월 {d:%d}일" 처럼 한글은 꼴 밖에."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "jarvis"
FMT = re.compile(r"\{[^{}\n]*:%[^{}\n]*[^\x00-\x7F][^{}\n]*\}")
STRF = re.compile(r"strftime\(\s*[fr]?[\"'][^\"'\n]*[^\x00-\x7F]")


def test_no_non_ascii_in_date_formats():
    bad = []
    for f in ROOT.rglob("*.py"):
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if FMT.search(line) or STRF.search(line):
                bad.append(f"{f.relative_to(ROOT.parent)}:{i}: {line.strip()[:100]}")
    assert not bad, "\n".join(bad)
