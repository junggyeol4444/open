"""웹 검색 말 56개('네이버에서 X 찾아줘', '구글에 X 쳐줘', 'X 네이버에 검색해줘', '인터넷에 X 검색', 'X 검색 좀 해줘', 'X 웹에서 찾아줘')가 깨끗한 검색어와 맞는 사이트로 가는지 본다.

    python tests/tools/search_fuzz.py
"""
import sys, itertools
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand as r
qs = ["강아지 사료", "오늘 환율 뉴스", "파이썬 리스트 정렬", "마인크래프트 플러그인"]
tm = [("네이버에서 {q} 찾아줘", "naver"), ("네이버에 {q} 검색해줘", "naver"), ("네이버로 {q} 검색", "naver"), ("구글에서 {q} 검색해줘", "google"), ("구글에 {q} 쳐줘", "google"),
      ("구글로 {q} 찾아봐", "google"), ("{q} 구글에서 찾아줘", "google"), ("{q} 네이버에 검색해줘", "naver"), ("{q} 검색해줘", None), ("{q} 검색 좀 해줘", None),
      ("{q} 인터넷에서 찾아줘", None), ("{q} 좀 검색해 봐", None), ("인터넷에 {q} 검색", None), ("{q} 웹에서 찾아줘", None)]
bad = []
for q, (tp, eng) in itertools.product(qs, tm):
    t = tp.format(q=q); u = r(t); a = u["args"]
    query = a.get("query") or a.get("q") or a.get("text")
    site = str(a.get("site") or a.get("engine") or "")
    if u["intent"] != "search_web" or query != q or (eng and eng not in site.lower() and not (eng == "naver" and "네이버" in site) and not (eng == "google" and "구글" in site)):
        bad.append((t, u["intent"], a))
for b in bad: print(b)
print(len(qs) * len(tm), "tried;", len(bad), "wrong")
