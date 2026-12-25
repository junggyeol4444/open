"""파일 찾기 말 19개('회의록 문서 찾아줘', '바탕화면에 있는 엑셀 파일 찾아줘', '어제 받은 pdf')가 맞는 찾을 말·종류·날짜·폴더로 가는지 본다.

    python tests/tools/file_find_fuzz.py
"""
import sys
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand as r
cases = [  # 말, 의도, 기대 args 일부
    ("보고서 파일 찾아줘", "find_file", {"query": "보고서"}), ("보고서 찾아줘 파일", "find_file", {"query": "보고서"}),
    ("pdf 파일 찾아줘", "find_file", {"exts": ["pdf"]}), ("어제 받은 pdf 찾아줘", "find_file", {"exts": ["pdf"], "days": 2}),
    ("최근 일주일 엑셀 파일 찾아줘", "find_file", {"days": 7}), ("견적서 엑셀 찾아줘", "find_file", {"query": "견적서"}),
    ("오늘 다운받은 파일 찾아줘", "find_file", {"days": 1, "query": ""}), ("사진 파일 찾아줘", "find_file", {}), ("회의록 문서 찾아줘", "find_file", {"query": "회의록"}),
    ("이력서 파일 어디 있어", "find_file", {"query": "이력서"}),
    ("바탕화면에 있는 엑셀 파일 찾아줘", "find_file", {"query": "", "folder": "바탕화면"}), ("다운로드 폴더에서 pdf 찾아줘", "find_file", {"exts": ["pdf"], "folder": "다운로드"}),
    ("바탕 화면에 있는 보고서 파일 찾아줘", "find_file", {"query": "보고서", "folder": "바탕화면"}), ("내 문서에서 계약서 파일 찾아줘", "find_file", {"query": "계약서", "folder": "내문서"}),
    ("2024 결산 보고서 파일 찾아줘", "find_file", {"query": "2024 결산 보고서"}), ("이번 주 만든 ppt 찾아줘", "find_file", {"days": 7, "query": ""}),
    ("다운로드 폴더 열어줘", "act", {"op": "open_app"}), ("바탕화면 폴더 열어", "act", {"op": "open_app"}), ("문서 폴더 열어줘", "act", {"op": "open_app"}),
]
bad = []
for t, intent, want in cases:
    u = r(t); a = u["args"]
    if u["intent"] != intent or any(a.get(k) != v for k, v in want.items()):
        bad.append((t, intent, want, u["intent"], a))
for b in bad: print(b)
print(len(cases), "tried;", len(bad), "wrong")
