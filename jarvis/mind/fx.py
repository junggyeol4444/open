"""환율 (Frankfurter API, 키 없음, 중앙은행 기준 환율).

GET https://api.frankfurter.dev/v2/rate/{base}/{quote} -> {"date", "base", "quote", "rate"}  (OpenAPI 문서 기준)
기준 환율은 하루 한두 번 발표되는 값이라 은행에서 실제로 바꿀 때 값과 다르다. 그 날짜를 같이 말한다.
"""

from __future__ import annotations

import json
import re
import urllib.request

API = "https://api.frankfurter.dev/v2/rate"
NAMES = {"달러": "USD", "불": "USD", "usd": "USD", "엔": "JPY", "엔화": "JPY", "jpy": "JPY", "유로": "EUR", "eur": "EUR",
         "위안": "CNY", "위안화": "CNY", "cny": "CNY", "파운드": "GBP", "gbp": "GBP", "원": "KRW", "원화": "KRW", "krw": "KRW",
         "대만달러": "TWD", "홍콩달러": "HKD", "캐나다달러": "CAD", "호주달러": "AUD", "바트": "THB", "페소": "PHP"}
_NAME_RE = "|".join(sorted((re.escape(k) for k in NAMES), key=len, reverse=True))


def _get(url: str, timeout: float = 10.0) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "jarvis-open/0.1", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def parse(t: str) -> tuple[float, str, str] | None:
    """'100달러는 몇 원', '달러 환율', '엔화 환율', '50유로 얼마' -> (금액, 바꿀 돈, 받을 돈)"""
    s = t.lower().replace(",", "")
    s = re.sub(r"(\d+(?:\.\d+)?)\s*억", lambda m: f"{float(m.group(1)) * 1e8:g}", s)
    s = re.sub(r"(\d+(?:\.\d+)?)\s*만", lambda m: f"{float(m.group(1)) * 1e4:g}", s)
    s = re.sub(r"(\d+(?:\.\d+)?)\s*천", lambda m: f"{float(m.group(1)) * 1e3:g}", s)
    m = re.search(rf"(\d+(?:\.\d+)?)?\s*(?<![가-힣a-z])({_NAME_RE})", s)   # '후원'의 '원' 같은 것 빼기
    if m and not m.group(1) and not re.search(r"(환율|환전)", s) \
            and not re.fullmatch(rf"\s*(오늘|지금|요즘)?\s*({_NAME_RE})\s*(화)?\s*(는|가|이|은)?\s*(지금|오늘)?\s*(얼마|얼마야|얼마예요|얼마임|시세|시세\s*어때)\S*\s*\??\s*", s):
        return None   # 금액도 '환율'도 없으면 돈 얘기가 아님 ('엔진 얼마야' 등). '엔화 얼마야', '달러 지금 얼마'는 환율
    if not m or not re.search(rf"(환율|몇\s*({_NAME_RE})|얼마|원으로|원화로|(한국|우리\s*나라)\s*돈\s*(으로|로)|원화\s*로|원이야|원\s*이에요|바꾸면|환전|({_NAME_RE})\s*(으로|로)\s*(바꿔|계산|환산|$))", s):
        return None
    amount = float(m.group(1)) if m.group(1) else 1.0
    frm = NAMES[m.group(2)]
    if frm == "KRW" and not m.group(1) and not re.search(r"(환율|환전)", s):
        return None   # '원 얼마야'는 환율 질문이 아님
    m2 = re.search(rf"({_NAME_RE})\s*(으로|로|이면|는|은)?\s*(몇|얼마|바꾸|환산)", s[m.end():])
    to = NAMES[m2.group(1)] if m2 else ("KRW" if frm != "KRW" else "USD")
    if frm == to:
        return None
    return amount, frm, to


def rate(frm: str, to: str, get=None) -> dict:
    d = (get or _get)(f"{API}/{frm}/{to}")
    if "rate" not in d:
        raise RuntimeError(d.get("message") or "환율을 못 받았어요")
    return d


def answer(t: str, get=None) -> str | None:
    p = parse(t)
    if p is None:
        return None
    amount, frm, to = p
    d = rate(frm, to, get)
    r = float(d["rate"])
    fmt = lambda v: f"{v:,.2f}".rstrip("0").rstrip(".") if v < 100 else f"{v:,.0f}"
    line = f"{fmt(amount)} {frm} = {fmt(amount * r)} {to}"
    if frm == "JPY" and to == "KRW" and amount == 1:
        line += f" (100엔 = {fmt(100 * r)}원)"
    return f"{line}. {d.get('date', '')} 기준 환율이에요 (Frankfurter, 중앙은행 기준값이라 은행·카드로 바꿀 때 값과 달라요)."
