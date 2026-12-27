"""계산과 단위 바꾸기 (언어 모델 없이, 틀리지 않게).

- 계산: 숫자와 + - * / // % ** ( ) 만 받는 안전한 계산 (파이썬 ast 로 읽음, eval 안 씀).
  한국어 말(더하기·빼기·곱하기·나누기, 제곱)과 ×·÷·^, 만·억, 1,000 같은 쉼표도 받음.
- 단위: 길이·무게·넓이·부피·온도·시간·속도·데이터.
  데이터는 1KB = 1024B (윈도우 탐색기와 같은 방식)로 계산하고 그렇다고 말함.
- 환율처럼 날마다 바뀌는 것은 여기서 하지 않음 (웹 검색으로).
"""

from __future__ import annotations

import ast
import math
import operator
import re

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow}


def _eval(node):
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        a, b = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and (abs(b) > 100 or abs(a) > 1e6):
            raise ValueError("너무 큰 거듭제곱")
        return _OPS[type(node.op)](a, b)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v = _eval(node.operand)
        return -v if isinstance(node.op, ast.USub) else v
    raise ValueError("계산할 수 없는 식")


def _korean_numbers(t: str) -> str:
    t = re.sub(r"(\d),(\d{3})", r"\1\2", t)
    t = re.sub(r"(\d),(\d{3})", r"\1\2", t)
    t = re.sub(r"(\d+(?:\.\d+)?)\s*억\s*(\d+(?:\.\d+)?)\s*만", lambda m: f"({m.group(1)}*100000000+{m.group(2)}*10000)", t)
    t = re.sub(r"(\d+(?:\.\d+)?)\s*억", r"(\1*100000000)", t)
    t = re.sub(r"(\d+(?:\.\d+)?)\s*만", r"(\1*10000)", t)
    t = re.sub(r"(\d+(?:\.\d+)?)\s*천", r"(\1*1000)", t)
    return t


def to_expr(text: str) -> str | None:
    t = re.sub(r"(?<=[\d만천억])\s*원(?=\s*의)", "", text)   # '3만원의 15%'
    t = _korean_numbers(t)
    num = r"(\d+(?:\.\d+)?|\([^()]*\))"
    t = re.sub(num + r"\s*원?\s*(을|를|은|는)?\s*(\d{1,3})\s*(명|사람)\s*(이서|이|에서|으로|한테|끼리)?\s*(나누면|나눠|나누기|엔빵|n빵|N빵|더치)\S*", r"(\1/\3)", t)   # '5만원 3명이서 나누면'
    t = re.sub(r"(\d{1,3})\s*(명|사람)\s*(이서|이|에서|끼리)?\s*" + num + r"\s*원?\s*(을|를)?\s*(나누면|나눠|엔빵|n빵|N빵|더치)\S*", r"(\4/\1)", t)   # '3명이서 5만원 나누면'
    t = re.sub(r"(\d+(?:\.\d+)?)\s*(퍼센트|%)\s*(는|은)?\s*(얼마|몇)\S*\s*" + num + r"\s*원?\s*의\s*$", r"(\5*\1/100)", t)   # '15%는 얼마야 8만원의'
    t = re.sub(r"(?<=[\d)])\s*원(?=\s*(에서|을|를|이|가|은|는|짜리)?\s*\d+(?:\.\d+)?\s*(퍼센트|%|프로)\s*(할인|세일|싸게|빼|추가|더|올려|인상))", "", t)
    t = re.sub(r"(\d+(?:\.\d+)?)\s*(퍼센트|%|프로)\s*(할인|세일)\s*(하면|한|된|받으면|가격|하면은)?\s*" + num + r"\s*원?\s*(은|는|이|가)?\s*(얼마|몇)?\S*$",
               r"(\5*(100-\1)/100)", t)   # '15% 할인하면 3만원은'
    t = re.sub(num + r"\s*(에서|을|를|이|가|은|는|짜리)?\s*(\d+(?:\.\d+)?)\s*(퍼센트|%|프로)\s*(할인|세일|싸게|빼)\S*", r"(\1*(100-\3)/100)", t)   # '3만원에서 15% 할인'
    t = re.sub(num + r"\s*(에서|을|를|이|가|은|는|짜리)?\s*(\d+(?:\.\d+)?)\s*(퍼센트|%|프로)\s*(추가|더|올려|인상)\S*", r"(\1*(100+\3)/100)", t)   # '3만원에서 10% 더'
    t = re.sub(num + r"\s*의\s*(\d+(?:\.\d+)?)\s*(퍼센트|%)", r"(\1*\2/100)", t)   # 3만의 10%
    t = re.sub(num + r"\s*의\s*(\d+(?:\.\d+)?)\s*(제곱|승)(?!근)", r"(\1**\2)", t)        # 2의 10제곱, 2의 10승
    t = re.sub(r"(제곱근|루트)\s*(\d+(?:\.\d+)?)", r"(\2**0.5)", t)   # '루트 2'
    t = re.sub(r"(?<=[\d)])\s*(원|개|명|번|달러|시간|분|초)(?=\s|$|[+\-*/])", " ", t)
    t = re.sub(r"(\d+(?:\.\d+)?)\s*(제곱근|루트)", r"(\1**0.5)", t)
    t = re.sub(r"(\d+(?:\.\d+)?)\s*(세제곱)", r"(\1**3)", t)
    t = re.sub(r"(\d+(?:\.\d+)?)\s*(제곱)", r"(\1**2)", t)
    for k, v in (("더하기", "+"), ("플러스", "+"), ("빼기", "-"), ("마이너스", "-"), ("곱하기", "*"), ("나누기", "/"),
                 ("×", "*"), ("x", "*"), ("X", "*"), ("÷", "/"), ("^", "**")):
        t = t.replace(k, v)
    t = re.sub(r"(은|는|이|가)?\s*(얼마|몇)\S*|계산\S*|=|\?", " ", t)
    t = re.sub(r"(?<=[\d)])\s*(은|는|이야|야|이지|일까|이에요|예요)\s*$", "", t.strip())   # '3 곱하기 7은?'
    t = t.strip()
    if not re.fullmatch(r"[\d\.\s\+\-\*/%\(\)]+", t) or not re.search(r"\d\s*[\+\-\*/%]", t):
        return None
    return t


def calculate(text: str) -> tuple[str, float | None] | None:
    """(식, 값). 식처럼 보이지 않으면 None, 식인데 못 푸는 것(0으로 나누기 등)은 값이 None."""
    m = re.fullmatch(r"\s*(-?\d{1,9})\s*(부터|에서)\s*(-?\d{1,9})\s*까지\s*(다\s*|모두\s*|전부\s*)?(더하면|더한\s*값|합|합은|합계|더해\s*줘|더해줘|더해)\s*(얼마|몇)?\S*\s*\??", text)
    if m:   # '1부터 10까지 더하면' (등차수열 합: (첫 수 + 끝 수) × 개수 ÷ 2)
        a, b = int(m.group(1)), int(m.group(3))
        if a > b:
            a, b = b, a
        return f"{a}+…+{b}", (a + b) * (b - a + 1) // 2
    expr = to_expr(text)
    if expr is None:
        return None
    try:
        return expr, _eval(ast.parse(expr, mode="eval"))
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return expr, None


def fmt(v: float) -> str:
    if isinstance(v, float) and (math.isinf(v) or math.isnan(v)):
        return str(v)
    if float(v).is_integer() and abs(v) < 1e15:
        return f"{int(v):,}"
    return f"{v:,.6f}".rstrip("0").rstrip(".")


# --- 단위 -----------------------------------------------------------------
# 각 단위를 기준 단위로 바꾸는 배수 (온도는 따로)
UNITS: dict[str, tuple[str, float]] = {}


def _add(kind: str, base: float, *names: str) -> None:
    for n in names:
        UNITS[n.lower()] = (kind, base)


_add("길이", 1000, "km", "킬로미터", "키로", "킬로")
_add("길이", 1, "m", "미터")
_add("길이", 0.01, "cm", "센티미터", "센티", "센치")
_add("길이", 0.001, "mm", "밀리미터", "밀리")
_add("길이", 1609.344, "mile", "miles", "마일")
_add("길이", 0.0254, "inch", "in", "인치")
_add("길이", 0.3048, "ft", "feet", "foot", "피트")
_add("길이", 0.9144, "yd", "야드")
_add("무게", 1000, "kg", "킬로그램", "키로그램")
_add("무게", 1, "g", "그램")
_add("무게", 0.001, "mg", "밀리그램")
_add("무게", 1_000_000, "t", "톤")
_add("무게", 453.59237, "lb", "lbs", "파운드")
_add("무게", 28.349523125, "oz", "온스")
_add("무게", 3.75, "돈")
_add("무게", 600, "근")
_add("넓이", 1, "m2", "㎡", "제곱미터")
_add("넓이", 400 / 121, "평")
_add("넓이", 1_000_000, "km2", "㎢", "제곱킬로미터")
_add("부피", 1, "l", "리터")
_add("부피", 0.001, "ml", "밀리리터")
_add("부피", 3.785411784, "gal", "gallon", "갤런")
_add("시간", 1, "s", "초")
_add("시간", 60, "min", "분")
_add("시간", 3600, "h", "시간")
_add("시간", 86400, "일")
_add("시간", 604800, "주")
_add("시간", 31536000, "년")   # 365일 기준 (윤년은 366일)
_add("속도", 1, "km/h", "킬로미터매시", "시속")
_add("속도", 3.6, "m/s", "초속")
_add("속도", 1.609344, "mph", "마일매시")
_add("데이터", 1, "b", "byte", "바이트")
_add("데이터", 1024, "kb", "킬로바이트")
_add("데이터", 1024 ** 2, "mb", "메가", "메가바이트")
_add("데이터", 1024 ** 3, "gb", "기가", "기가바이트")
_add("데이터", 1024 ** 4, "tb", "테라", "테라바이트")
for _n in ("섭씨", "°c", "℃", "c", "화씨", "°f", "℉", "f", "켈빈", "k"):
    UNITS[_n] = ("온도", 0)

_TEMP = {"섭씨": "C", "°c": "C", "℃": "C", "c": "C", "화씨": "F", "°f": "F", "℉": "F", "f": "F", "켈빈": "K", "k": "K"}
_NAMES = sorted(UNITS, key=len, reverse=True)
_UNIT_RE = "|".join(re.escape(n) for n in _NAMES)


def _temp(v: float, a: str, b: str) -> float:
    c = {"C": v, "F": (v - 32) * 5 / 9, "K": v - 273.15}[a]
    return {"C": c, "F": c * 9 / 5 + 32, "K": c + 273.15}[b]


def find_units(text: str) -> tuple[float, str, str] | None:
    """'10마일은 몇 킬로미터야', '섭씨 30도는 화씨로', '30평은 몇 제곱미터' -> (값, 단위1, 단위2)"""
    t = _korean_numbers(text).replace(",", "")
    t = re.sub(r"\((\d+(?:\.\d+)?)\*(\d+)\)", lambda m: str(float(m.group(1)) * int(m.group(2))), t)
    if re.search(r"\d\s*킬로(?!미터|그램|바이트)", t):   # '10킬로는 몇 파운드': 묻는 단위로 무게·길이를 정함
        unit = "킬로그램" if re.search(r"(파운드|그램|온스|근|kg|lb)", t, re.I) else ("킬로미터" if re.search(r"(마일|미터|야드|피트|km)", t, re.I) else None)
        if unit is None:
            return None
        t = re.sub(r"(\d)\s*킬로(?!미터|그램|바이트)", r"\1" + unit, t)
    m = re.search(r"(-?\d+(?:\.\d+)?)\s*도\s*(는|은|면|가)?\s*(화씨|섭씨)\s*(로|으로|는|면)", t)
    if m and not re.search(r"(섭씨|화씨|켈빈)\s*-?\d", t):   # '30도는 화씨로': 반대쪽 온도로 봄
        t = t[:m.start()] + ("섭씨 " if m.group(3) == "화씨" else "화씨 ") + m.group(1) + "도는 " + m.group(3) + "로" + t[m.end():]
    m = re.search(rf"(섭씨|화씨|켈빈)\s*(-?\d+(?:\.\d+)?)\s*도", t)
    if m:
        v, u1 = float(m.group(2)), m.group(1)
        rest = t[m.end():]
    else:
        m = re.search(rf"(-?\d+(?:\.\d+)?)\s*({_UNIT_RE})(?![a-zA-Z])", t, re.I)
        if not m:
            return None
        v, u1 = float(m.group(1)), m.group(2)
        rest = t[m.end():]
    # 바꿀 단위는 '몇 킬로미터', '화씨로', 'km 로' 처럼 물어보는 꼴일 때만 ('메일'의 '일' 같은 것 빼기)
    m2 = (re.search(rf"몇\s*({_UNIT_RE})(?![a-zA-Z])", rest, re.I)
          or re.search(rf"(?<![가-힣a-zA-Z])({_UNIT_RE})\s*(?:으로|로)(?![가-힣])", rest, re.I)
          or re.search(rf"(?<![가-힣a-zA-Z])({_UNIT_RE})\s*(?:으로|로)\s*(?:몇|얼마|바꾸|바꿔|환산|변환|하면|치면)", rest, re.I))
    if not m2:
        return None
    u2 = m2.group(1)
    k1, k2 = UNITS[u1.lower()][0], UNITS[u2.lower()][0]
    if k1 != k2 or u1.lower() == u2.lower():
        return None
    return v, u1, u2


def convert(text: str) -> str | None:
    got = find_units(text)
    if got is None:
        return None
    v, u1, u2 = got
    kind, b1 = UNITS[u1.lower()]
    _, b2 = UNITS[u2.lower()]
    if kind == "온도":
        out = _temp(v, _TEMP[u1.lower()], _TEMP[u2.lower()])
        return f"{fmt(v)}{'도' if u1 in ('섭씨', '화씨', '켈빈') else u1} ({u1}) = {fmt(round(out, 2))} ({u2})"
    out = v * b1 / b2
    note = " (1KB = 1024바이트 기준, 윈도우 탐색기와 같음)" if kind == "데이터" else (" (1년 = 365일 기준, 윤년은 366일)" if "년" in (u1, u2) else "")
    return f"{fmt(v)}{u1} = {fmt(round(out, 6))}{u2}{note}"
