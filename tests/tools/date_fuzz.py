"""'낼모레', '3일 뒤', '일주일 뒤', '이번 달 말', '1월 1일', '3/1' 같은 날짜 말이 맞는 날로 잡히는지 본다 (2026-12-25 금요일 기준).

    python tests/tools/date_fuzz.py
"""
import sys
from datetime import datetime, date
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.when import parse_when
NOW = datetime(2026, 12, 25, 9, 0)   # 금요일
cases = [("오늘", date(2026,12,25)), ("내일", date(2026,12,26)), ("모레", date(2026,12,27)), ("글피", date(2026,12,28)), ("낼모레", date(2026,12,27)),
         ("12월 31일", date(2026,12,31)), ("1월 1일", date(2027,1,1)), ("1월 3일", date(2027,1,3)), ("내년 1월 5일", date(2027,1,5)),
         ("29일", date(2026,12,29)), ("3일", date(2027,1,3)), ("31일", date(2026,12,31)),
         ("월요일", date(2026,12,28)), ("다음주 월요일", date(2026,12,28)), ("다다음주 월요일", date(2027,1,4)), ("이번주 토요일", date(2026,12,26)),
         ("다음 주 금요일", date(2027,1,1)), ("담주 수요일", date(2026,12,30)), ("금요일", date(2026,12,25)), ("이번 주 일요일", date(2026,12,27)),
         ("3일 뒤", date(2026,12,28)), ("3일 후", date(2026,12,28)), ("일주일 뒤", date(2027,1,1)), ("1주일 후", date(2027,1,1)), ("2주 뒤", date(2027,1,8)),
         ("열흘 뒤", date(2027,1,4)), ("한 달 뒤", date(2027,1,25)), ("사흘 뒤", date(2026,12,28)), ("이틀 뒤", date(2026,12,27)),
         ("2027년 3월 1일", date(2027,3,1)), ("2027-03-01", date(2027,3,1)), ("3/1", date(2027,3,1)), ("새해 첫날", date(2027,1,1)), ("크리스마스", date(2026,12,25)),
         ("다음 달 1일", date(2027,1,1)), ("이번 달 말", date(2026,12,31)), ("월말", date(2026,12,31))]
bad = []
for w, d in cases:
    for t in (f"{w} 오후 3시에 치과 일정 넣어줘", f"{w} 일정 알려줘"):
        p = parse_when(t, NOW)
        got = p.day or (p.start.date() if p.start else None) or p.range_start
        if got != d:
            bad.append((t, got))
for b in bad: print(b)
print(len(cases)*2, "tried;", len(bad), "wrong")
