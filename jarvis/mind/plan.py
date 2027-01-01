"""여러 일 한 번에: "내일 일정 보고 김팀장에게 메일 보내고 거실 불 꺼줘".

1) 규칙으로 '...하고', '...고', '그리고', '다음에' 에서 나눠 본다. 나눈 조각이 모두 할 일로 알아들어지면 쓴다.
2) 안 되면 언어 부품에게 나눠 달라고 한다 (원래 말의 낱말로만 쓴 조각만 받음).
3) 차례로 하나씩 한다. 조각마다 안전 장치를 따로 거친다 (보내기·지우기·켜고 끄기는 그때그때 묻기).
   앞 조각의 결과는 다음 조각의 재료로 넘긴다 ("그거 메일로 보내줘"). 앞 조각이 실패하면 멈추고 알린다.
"""

from __future__ import annotations

import re

_SPLIT = re.compile(r"(?:\s*,\s*그리고\s+|\s+그리고\s+|\s*(?:한|하고\s*난)\s*다음(?:에)?\s+|(?:(?<=[켜꺼줘해춰])|(?<=열어)|(?<=닫아)|(?<=틀어)|(?<=올려)|(?<=내려))\s+(?:그\s*)?다음(?:에)?\s+|\s*(?:한|하고\s*나서|하고\s*나면)\s+|"
                    r"(?<=[가-힣])(?<![다라자냐])고\s+(?=\S)|(?:(?<=열어)|(?<=켜))서\s+(?=[\d.]))")   # '송금했다고 메일 보내줘'의 '~다고'는 전할 말이라 나누지 않음
_INFO = r"(일정|스케줄|날씨|미세\s*먼지|뉴스|환율|할\s*일|메일|안\s*읽은\s*메일)"
_JOIN = r"\s*(?:이랑|랑|하고|와|과|그리고|,)\s*"
_PAIR = re.compile(r"^\s*((?:오늘|내일|낼|모레|이번\s*주|다음\s*주)\s+)?" + _INFO + _JOIN + _INFO + r"(?:" + _JOIN + _INFO + r")?(?:" + _JOIN + _INFO + r")?"
                   + r"\s*(?:도|까지|은|는)?\s*(?:좀\s*)?(?:다\s*)?(알려\s*줘|알려줘|보여\s*줘|보여줘|확인해\s*줘|확인해줘|어때|뭐야|뭐\s*있어|말해\s*줘|말해줘)?\s*\??\s*$")


def _info_pair(text: str) -> list[str]:
    """'오늘 일정이랑 날씨 알려줘' -> ['오늘 일정 알려줘', '오늘 날씨 알려줘'] (전에는 일정만 알려줬음)."""
    m = _PAIR.match(_space(text))
    if not m:
        return []
    same = {"스케줄": "일정", "안읽은메일": "메일"}
    names = [n for n in m.groups()[1:5] if n]
    keys = [same.get(re.sub(r"\s", "", n), re.sub(r"\s", "", n)) for n in names]
    if len(set(keys)) != len(keys):
        return []   # '일정이랑 스케줄'은 한 가지
    day = (m.group(1) or "").strip()
    return [f"{day} {n} 알려줘".strip() for n in names]   # '일정이랑 날씨랑 뉴스'도 셋 다


_VERB_END = re.compile(r"(해줘|해 줘|줘|해|하자|해라|주세요|해요)\s*[.!?]?\s*$")


def _finish(part: str) -> str:
    """'일정 확인하' -> '일정 확인해줘', '불 끄' -> '불 꺼줘' 처럼 끝을 붙여 혼자 알아듣게."""
    p = part.strip(" ,.")
    if re.search(r"(어때|뭐야|뭐\s*있어|있어|없어|어디야|언제야|몇\s*시야)\s*[?？]?\s*$", p):
        return p   # '날씨 어때 그리고 일정은?': 묻는 말에 '해줘'를 붙이지 않음 (전에는 '날씨 어때 해줘')
    if _VERB_END.search(p) or re.match(r"^(메모|기억|할\s*일\s*추가|알려|적어)\s*(해|해\s*줘|해줘|줘|남겨\s*줘)\s+\S", p):
        return p   # '메모해줘 우유 사기 그리고 ...': 앞에 시키는 말이 있으면 끝에 '해줘'를 붙이지 않음 (전에는 '우유 사기 해줘'를 메모했음)
    fixes = [("깨워주", "깨워줘"), ("맞추", "맞춰줘"), ("넣", "넣어줘"), ("추가하", "추가해줘"), ("꺼", "꺼줘"), ("열어", "열어줘"), ("닫아", "닫아줘"), ("틀어", "틀어줘"), ("쓰", "써줘"), ("보여주", "보여줘"), ("말해주", "말해줘"), ("확인하", "확인해줘"), ("하", "해줘"), ("끄", "꺼줘"), ("켜", "켜줘"), ("보", "보여줘"), ("알려주", "알려줘"),
             ("찾", "찾아줘"), ("줄이", "줄여줘"), ("올리", "올려줘"), ("키우", "키워줘"), ("내리", "내려줘"),
             ("틀", "틀어줘"), ("멈추", "멈춰줘"), ("알아보", "알아봐줘"), ("보내", "보내줘"), ("읽", "읽어줘"), ("열", "열어줘"), ("닫", "닫아줘"), ("잠그", "잠가줘"),
             ("바꾸", "바꿔줘"), ("켜", "켜줘"), ("만들", "만들어줘"), ("정리하", "정리해줘"), ("잡", "잡아줘")]   # '회의 잡고 ~' -> '회의 잡아줘'
    for a, b in fixes:
        if p.endswith(a):
            return p[: -len(a)] + b
    if re.fullmatch(r"(볼륨|소리|음량|밝기|화면\s*밝기)\s*\d{1,3}\s*(%|퍼센트)?", p):
        return p   # '볼륨 30 그리고 불 꺼'의 '볼륨 30'은 그대로 알아들음 (전에는 '볼륨 30 해줘'가 되어 나누지 못했음)
    return p + " 해줘"


_LEAVE = re.compile(r"(그대로|그냥|가만)\s*(둬|두어|두고|놔|놔둬|놔두고|둬요|두세요|놔\s*둬)\s*$|(은|는)\s+(켜|꺼|열어|잠가|닫아)\s*(둬|두어|두고|놔|놔둬|놔두고|둬요|두세요)\s*$|"
                    r"지\s*(마|말아|말아줘|마세요)\S*\s*$")   # '에어컨 켜 둬'(켜서 두기)는 할 일이라 버리지 않음, '선풍기는 켜 두고'(손대지 말기)는 버림


def drop_corrected(text: str) -> str:
    """'에어컨 켜줘? 아니 꺼줘' -> '에어컨 꺼줘', '거실 불 켜, 아니 꺼' -> '거실 불 꺼': 고쳐 말하면 뒤쪽만 (전에는 켜고 나서 껐음).
    뒤쪽이 동사뿐이면 앞쪽 기기 이름을 붙임."""
    t = text.strip()
    if "'" in t or '"' in t:
        return text
    m = re.match(r"^(.+?)\s*[,.?!]*\s+(아니|아니야|아냐|아니다|아\s*아니|아니\s*잠깐)\s*[,.]?\s+(.+)$", t)
    if not m or not re.search(r"((켜|꺼|끄|열어|닫아|보내|틀어|맞춰|줘|해)\S*|\d\s*(도|%|퍼센트)\s*(로|으로))\s*$", m.group(1).rstrip(" ,.?!")):
        return text
    first, second = m.group(1).rstrip(" ,.?!"), m.group(3).strip()
    if re.fullmatch(r"(좀\s*)?(켜|꺼|켜줘|꺼줘|켜\s*줘|꺼\s*줘|열어|닫아|열어줘|닫아줘|\d{1,2}\s*도로?\s*\S*|밝기\s*\d{1,3}\S*|\d{1,3}\s*(%|퍼센트)\s*(로|으로)?\s*\S*)", second):
        from jarvis.mind.understand import rule_understand

        prev = rule_understand(first)
        dev = prev["args"].get("device") if prev["intent"] == "home" else None
        if isinstance(dev, str) and dev:
            return f"{dev} {second}"
    return second


def drop_leave(text: str) -> str:
    """'에어컨은 그대로 두고 불 꺼' -> '불 꺼', '거실 불 켜고 에어컨은 켜지 마' -> '거실 불 켜'.
    그대로 두라는·하지 말라는 쪽 조각은 버리고 할 일만 남김. 할 일이 하나도 안 남으면 원래 말 그대로 (그 말은 따로 '안 함'으로 처리됨)."""
    t = text.strip()
    if "'" in t or '"' in t or not re.search(r"(둬|두고|놔|지\s*마|지\s*말)", t):
        return text
    m = re.match(r"^(.+?)지\s*말고\s+(.+)$", t)
    if m and not re.search(r"(잊|까먹)", m.group(1)):   # '에어컨 켜지 말고 그냥 둬' -> '그냥 둬' (하지 말라는 쪽을 할 일로 남기지 않음)
        t = m.group(2).strip()
        if _LEAVE.search(t) and not re.search(r"(,|고\s)", t):
            return t
    t2 = re.sub(r"(두|놔두|놔)고\s+", r"\1어, ", t)   # '그대로 두고 불 꺼' -> '그대로 두어, 불 꺼'
    parts = [p.strip() for p in re.split(r"\s*,\s*|\s+그리고\s+|(?<=[가-힣])(?<![다라자냐])(?<!그리)고\s+|(?<=줘)\s+|(?<=해)\s+(?=\S+\s*(?:은|는)\s)|(?<=[가-힣])[.!?]+\s+", t2) if p and p.strip()]
    if len(parts) < 2:
        return text
    keep = [p for p in parts if not _LEAVE.search(p)]
    if not keep or len(keep) == len(parts):
        return text
    return ", ".join(keep)


def _space(text: str) -> str:
    """'안방불끄고거실불켜' -> '안방불끄고 거실불켜' (띄어쓰기 없는 두 명령).
    '에어컨 켜지 말고 선풍기 켜' -> '선풍기 켜' (하지 말라는 쪽은 나누지 않고 버림. 전에는 에어컨을 켰음)."""
    from jarvis.mind.understand import drop_leave

    text = drop_leave(text)   # '거실 불 끄고 안방 불 켜고 잘게'
    m = re.match(r"^(.+?)지\s*말고\s+(.+)$", text.strip())
    if m and not re.search(r"(잊|까먹)", m.group(1)):
        text = m.group(2)
    if re.search(r"(불|에어컨|선풍기|조명|플러그)", text) and " " not in text.strip():
        return re.sub(r"(끄|켜|꺼)고(?=\S)", r"\1고 ", text)
    return text


_T1 = r"(?:(?:오늘|내일|낼|모레)\s*)?(?:오전|오후|아침|저녁|밤|새벽)?\s*\d{1,2}\s*시(?:\s*\d{1,2}\s*분|\s*반)?"
_TWO_ALARM = re.compile(r"\s*(?:알람|모닝콜)\s*(?:을|를)?\s*(" + _T1 + r")\s*(?:이랑|랑|하고|과|와|,|그리고)\s*(" + _T1 + r")\s*(?:에|으로|로)?\s*(?:두\s*개\s*)?(?:맞춰\S*|해\S*|줘)?\s*"
                        r"|\s*(" + _T1 + r")\s*(?:이랑|랑|하고|과|와|,)\s*(" + _T1 + r")\s*(?:에|으로|로)?\s*(?:알람|모닝콜)\s*(?:두\s*개\s*)?(?:맞춰\S*|해\S*|줘)?\s*")


def _two_alarms(text: str) -> list[str]:
    """'알람 7시랑 7시 10분', '7시하고 7시 반에 알람' -> ['7시 알람', '7시 10분 알람'] (전에는 '랑'이라는 알람 하나)."""
    m = _TWO_ALARM.fullmatch(text)
    if not m:
        return []
    a, b = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
    lead = re.match(r"\s*((?:(?:오늘|내일|낼|모레)\s*)?(?:오전|오후|아침|저녁|밤|새벽)?)", a).group(1).strip()
    if lead and not re.match(r"\s*(오늘|내일|낼|모레|오전|오후|아침|저녁|밤|새벽)", b):
        b = f"{lead} {b.strip()}"   # '내일 7시랑 7시 반' -> 둘 다 내일
    return [f"{a.strip()} 알람", f"{b.strip()} 알람"]


def split_rules(text: str) -> list[str]:
    from jarvis.mind.understand import _TEACH, rule_understand

    text = _space(text)
    two = _two_alarms(text)
    if two:
        return two
    if _TEACH.match(text.strip()):
        return []   # '퇴근이라고 하면 불 끄고 에어컨 꺼': 지금 할 여러 일이 아니라 가르치는 말 (전에는 바로 껐음)
    from jarvis.mind.understand import stream_when

    if stream_when(text):
        return []   # '방송 끝나고 10분 뒤에 불 꺼줘': 방송이 끝나는 때에 할 일이라 나누지 않음 (전에는 방송부터 끄려 했음)
    pair = _info_pair(text)
    if pair and all(rule_understand(p)["intent"] not in ("chat", "feedback") for p in pair):
        return pair
    if not pair and _PAIR.match(text):
        return []   # '일정하고 스케줄': 같은 것이라 한 번만

    raw = [x for x in _SPLIT.split(text.strip()) if x and x.strip()]
    if not re.search(r"['\"“”‘’]", text):   # '거실 불 꺼줘. 에어컨 켜줘': 문장 끝 '.·!·?'로도 나눔 (전에는 에어컨을 껐음)
        raw = [y for x in raw for y in re.split(r"(?<=[가-힣])[.!?]+\s+(?=\S)", x) if y and y.strip()]
        _bare = r"\s*(이거|그거|그걸|이걸)?\s*(꼭\s*)?(기억|저장|메모|적어|외워|잊지)\s*(해|해\s*줘|해\s*둬|둬|해\s*놔|줘|마|말아\s*줘)?\s*(줘|요|주세요)?\s*[.!]?\s*"
        merged: list[str] = []
        for x in raw:   # '내 생일은 3월 5일이야. 기억해 줘': 앞 말을 기억하라는 한 가지 (전에는 둘로 나눠 '해줘'를 붙였음)
            if merged and re.fullmatch(_bare, x) and (re.search(r"(이야|야|예요|에요|이에요|입니다|이거든|거든|이다|다|임|래|대)\s*[.!]?\s*$", merged[-1])
                                                    or (re.search(r"\S\s*(은|는)\s+\S", merged[-1]) and re.search(r"(\d+\s*\S{0,2}|[A-Za-z0-9]+)\s*[.!]?\s*$", merged[-1]))):   # '엄마 생일은 7월 1일. 기억해 줘'
                merged[-1] = merged[-1].rstrip(".!? ") + " " + x.strip()
            else:
                merged.append(x)
        raw = merged
    raw = [re.sub(r"^\s*(나서|그\s*다음에?|그다음에?|다음에|그리고|그러고\s*나서|이어서|그\s*뒤에|그\s*후에|바로|잠깐만?|그럼)\s+", "", x) for x in raw]   # '끄고 나서 선풍기 꺼줘'의 '나서'
    if not re.search(r"['\"“”‘’]", text):   # '거실 불 켜, 안방 불 꺼': 쉼표로 이은 명령 (전에는 둘 다 껐음). 따옴표 안의 쉼표는 안 나눔
        raw = [y for x in raw for y in re.split(r"(?<![다라자냐])(?:고)?\s*,\s*(?=\S)", x) if y and y.strip()]   # '바꾸고, 점검해' 의 '고,'도
    if len(raw) < 2:
        return []
    parts = [_finish(x) for x in raw[:-1]] + [raw[-1].strip()]
    day = re.match(r"^\s*(오늘|내일|낼|모레|이번\s*주|다음\s*주)\s", parts[0])
    if day:   # '내일 일정 보여주고 날씨도': 날씨도 내일
        parts = [parts[0]] + [p if re.search(r"(오늘|내일|낼|모레|주|요일|\d\s*일)", p) or not re.search(r"(날씨|일정|비|눈)", p) else f"{day.group(1)} {p}" for p in parts[1:]]
    lead = re.match(r"^\s*((?:오늘|내일|낼|모레)?\s*(?:오전|오후|아침|저녁|밤|새벽)?\s*\d{1,2}\s*시(?:\s*\d{1,2}\s*분|\s*반)?\s*(?:에|쯤에?)|(?:\d{1,3}\s*시간\s*(?:\d{1,3}\s*분\s*)?|\d{1,3}\s*분\s*)(?:뒤|후|있다가)\s*(?:에)?)\s+", parts[0])
    if lead:   # '10시에 거실 불 켜고 에어컨 꺼줘': 두 번째 것도 10시에 (전에는 바로 껐음)
        when_re = r"(\d{1,2}\s*시|\d+\s*(분|시간)\s*(뒤|후)|지금|바로|당장)"
        parts = [parts[0]] + [p if re.search(when_re, p) else f"{lead.group(1).strip()} {p}" for p in parts[1:]]
    for i in range(1, len(parts)):   # '선풍기 켜고 30분 뒤에 꺼줘', '에어컨 켜고 24도로 맞춰': 앞 기기를 이어 받음
        m = re.fullmatch(r"((?:(?:\d{1,4}\s*시간\s*(?:\d{1,4}\s*분\s*)?|\d{1,4}\s*분\s*)(?:뒤|후|있다가)\s*(?:에)?\s*)?)((?:도로|다시|그리고\s*)?\s*(?:켜\s*줘|켜줘|켜|꺼\s*줘|꺼줘|꺼|\d{1,2}(?:\.\d)?\s*도\s*(?:로|으로)?\s*(?:맞춰\S*|해\S*)?|밝기\s*\d{1,3}\s*(?:%|퍼센트)?\s*(?:으로|로)?\s*\S*))", parts[i].strip())
        if m:
            prev = rule_understand(parts[i - 1])
            dev = prev["args"].get("device") if prev["intent"] == "home" else None
            if dev and isinstance(dev, str):
                parts[i] = f"{m.group(1)}{dev} {m.group(2).strip()}".strip()
    for i in range(1, len(parts)):   # '거실 불 꺼줘 그리고 에어컨도', '에어컨 켜고 선풍기도': 앞의 시키는 말을 이어 받음 (전에는 나누지 못했음)
        md_ = re.fullmatch(r"\s*(.{1,15}?)\s*도\s*[.!]?\s*", parts[i])
        pv_ = re.search(r"(켜|꺼|끄|열어|닫아|틀어|잠가)\S*\s*$", parts[i - 1])
        if md_ and pv_ and not re.search(r"(켜|꺼|끄|열|닫|틀|잠)", md_.group(1)):
            parts[i] = f"{md_.group(1)} {'꺼' if pv_.group(1) == '끄' else pv_.group(1)}줘"
    if all(rule_understand(p)["intent"] not in ("chat", "feedback") for p in parts):
        return parts
    return []


_ASK = ("아래 말에 서로 다른 할 일이 2개 이상 차례로 들어 있으면 나눠라. 각 조각은 원래 말의 낱말을 그대로 써서 혼자 알아들을 수 있는 "
        "부탁 한 문장으로. 할 일이 하나뿐이면 steps 를 빈 목록으로. JSON: {\"steps\": [...]}")


def split_with_lang(text: str, lang) -> list[str]:
    try:
        d = lang.call(mode="json", text=_ASK, content=text)
    except Exception:
        return []
    steps = [str(s).strip() for s in (d.get("steps") or []) if str(s).strip()] if isinstance(d, dict) else []
    if len(steps) < 2 or len(steps) > 6:
        return []
    words = set(re.findall(r"[가-힣A-Za-z0-9@.]{2,}", text))
    for s in steps:
        # 원래 말에 없는 이름·주소를 지어내면 버림
        for w in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", s):
            if w not in text:
                return []
        sw = set(re.findall(r"[가-힣A-Za-z0-9]{2,}", s))
        if sw and not (sw & words):
            return []
    return steps


def looks_multi(text: str) -> bool:
    text = _space(text)
    if _two_alarms(text):
        return True
    if re.search(r"루틴\S*\s*(만들|저장|등록|추가|정해)\S*(\s*[:：]|\s)", text):
        return False   # '아침 루틴 만들어줘: 불 켜고 날씨 알려줘'는 루틴 하나 (단계는 루틴이 나눔)
    from jarvis.mind.understand import stream_when

    if stream_when(text):
        return False
    if _info_pair(text):
        return True   # '오늘 일정이랑 날씨 알려줘'
    if re.search(r"(열|켜)(고|어서|서)\s+[\d.,]+\s*(더하기|빼기|곱하기|나누기|[+\-*/x×÷])\s*[\d.,]+", text):
        return True   # '계산기 열고 3 더하기 5' (전에는 끝에 시키는 말이 없어 한 가지로 봤음)
    if re.search(r"\S\s*,\s*\S.*((켜|꺼|열어|닫아|줘|해|맞춰|올려|내려|틀어)\S*|\d{1,2}(\.\d)?\s*도\s*(로|으로)?|\d{1,3}\s*(%|퍼센트)\s*(로|으로)?)\s*[.!]?$", text) and not re.search(r"['\"“”‘’]", text) \
            and not re.search(r"(도\s*(돼|될까|되나|되니|되지)|야\s*(하나|할까|돼|되나)|할까|하나|일까|인가|나요|까요)\s*\??\s*$|\?\s*$", text) \
            and len(re.findall(r"(켜|꺼|끄|열어|닫아|맞춰|맞추|올려|내려|틀어|도\s*(?:로|으로)(?=\s|$)|(?:으로|로)\s*(?:해|하)(?=\S*\s*(?:,|$)))", text)) >= 2:   # '거실 불 켜, 안방 불 끄고, 에어컨 24도로' (전에는 끝이 '로'라 한 가지로 보고 불까지 24도로 맞추려 했음)
        return True   # '거실 불 켜, 안방 불 꺼': 쉼표로 이은 명령 두 개
    if re.search(r"[가-힣][.!?]+\s+\S.*(줘|해|켜|꺼|열어|닫아)\S*\s*[.!]?$", text) and not re.search(r"['\"“”‘’]", text):
        return True   # '거실 불 꺼줘. 에어컨 켜줘': 두 문장
    if re.search(r"[가-힣]고\s+메모\s*(해|해\s*줘|해줘|남겨)\S*\s+\S", text) and not re.search(r"(다|라)고\s+메모", text):
        return True   # '5분 타이머 맞추고 메모해줘 라면' (전에는 앞까지 메모 내용으로 넣었음)
    if re.search(r"(켜|꺼|줘|해|열어|닫아|맞춰|틀어|올려|내려)\s+(그\s*)?다음(에)?\s+\S", text):
        return True   # '거실 불 켜 다음에 에어컨 켜'
    return bool(re.search(r"(그리고|다음에|하고\s|고\s+\S.*(줘|해|눌러|클릭|열어|닫아|켜|꺼|들어가|가|맞춰|둬|놔|틀어|풀어|잠가|멈춰|지워|줄여|올려|내려|바꿔|키워|낮춰|높여|보내)요?$|고\s+.{1,15}도\s*$|고\s+\S.*(어둡게|밝게|세게|약하게|작게|크게|따뜻하게|시원하게)\s*(해\s*줘|해줘|해)?\s*$|[가-힣]고\s+(볼륨|소리|음량|밝기)\s*\d{1,3}\s*(%|퍼센트)?\s*$)", text)) and len(text.replace(" ", "")) >= 5   # '음악 틀고 불 꺼', '창 닫고 불 꺼' (전에는 너무 짧다고 한 가지로 봤음)
