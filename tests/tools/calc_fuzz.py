"""계산·단위 말을 여러 꼴로 만들어서, 계산으로 가는지, 답이 맞는지 본다 (알아듣기 + 계산 함수, 인터넷 안 씀).

    python tests/tools/calc_fuzz.py
"""
import sys, pathlib, itertools, re
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.calc import calculate, convert, money
from jarvis.mind.understand import rule_understand as r

ops = [("더하기", lambda a, b: a + b), ("빼기", lambda a, b: a - b), ("곱하기", lambda a, b: a * b), ("나누기", lambda a, b: a / b),
       ("+", lambda a, b: a + b), ("x", lambda a, b: a * b), ("*", lambda a, b: a * b), ("/", lambda a, b: a / b)]
nums = [(12, 4), (100, 25), (7, 3), (2500, 50)]
tails = ["", "은?", "는 얼마야", " 해줘", " 계산해줘", "은 몇이야"]
bad, n = [], 0
for (w, f), (a, b), tl in itertools.product(ops, nums, tails):
    t = f"{a} {w} {b}{tl}"
    n += 1
    if r(t)["intent"] != "calc":
        bad.append((t, "길", r(t)["intent"]))
        continue
    c = calculate(t)
    if c is None or c[1] is None or abs(c[1] - f(a, b)) > 1e-6:
        bad.append((t, "값", c))
pct = [("{w}의 {p}%", None), ("{w}의 {p}퍼센트", None), ("{w}에서 {p}% 할인하면", "off"), ("{w} {p}% 할인", "off"), ("{w}의 {p}프로", None)]
wons = [("3만원", 30000), ("12만원", 120000), ("5000원", 5000), ("50,000원", 50000)]
for (fm, kind), (ww, wv), p in itertools.product(pct, wons, (10, 15, 30)):
    t = fm.format(w=ww, p=p)
    n += 1
    if r(t)["intent"] != "calc":
        bad.append((t, "길", r(t)["intent"]))
        continue
    c = calculate(t)
    want = wv * (100 - p) / 100 if kind == "off" else wv * p / 100
    if c is None or c[1] is None or abs(c[1] - want) > 1e-6:
        bad.append((t, "값", c, want))
units = [("10킬로는 몇 마일", "6.21"), ("5마일은 몇 킬로미터", "8.04"), ("30도는 화씨로", "86"), ("1인치는 몇 센티", "2.54"), ("5평은 몇 제곱미터", "16.52"),
         ("1시간 반은 몇 분", "= 90분"), ("3일은 몇 시간", "72시간"), ("2리터는 몇 밀리리터", "2,000"), ("1킬로그램은 몇 그램", "1,000"), ("100화씨는 섭씨로", "37.7")]
for t, want in units:
    n += 1
    out = convert(t) or ""
    if r(t)["intent"] != "calc" or want not in out:
        bad.append((t, r(t)["intent"], out))
for t, want in [("팁 15% 계산 5만원", "팁 7,500원"), ("부가세 포함 11만원이면 공급가는", "공급가 100,000원"), ("10만원 부가세 얼마", "부가세 10,000원")]:
    n += 1
    out = money(t) or ""
    if r(t)["intent"] != "calc" or not out.startswith(want):
        bad.append((t, r(t)["intent"], out))
for x in bad[:15]:
    print(x)
print(n, "tried;", len(bad), "wrong")
