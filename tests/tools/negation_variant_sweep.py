"""'불 끄지 마 진짜', '절대 에어컨 켜지 마', '메일 보내진 마', '불 끄지 말랬지'처럼 말 끝이 '마'가 아니거나
'~지는 마'·'~진 마'로 바뀐 하지 말라는 말이 아무것도 하지 않는지 본다 (전에는 말 끝이 '마'일 때만 막아서 반대로 했음).

    python tests/tools/negation_variant_sweep.py
"""
import itertools
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from jarvis.mind.understand import rule_understand

READ = {("home", "state"), ("obs", "status")}
heads = ["불 끄", "거실 불 켜", "에어컨 켜", "선풍기 끄", "크롬 닫", "메일 보내", "방송 끄", "방송 켜", "녹화 시작하", "컴퓨터 끄", "볼륨 줄이",
         "알람 끄", "타이머 맞추", "현관문 열", "일정 지우", "음악 틀", "디스코드에 공지 올리", "마크 서버에 공지 보내",
         "크롬 열", "메모장 실행하", "휴지통 비우", "메모 지우", "할 일 지우", "일정 추가하", "녹화 끄", "화면 잠그", "와이파이 끄", "steve 킥하", "볼륨 올리", "창 최소화하"]
negs = ["{h}지 마 진짜", "{h}지 마 알았지", "{h}지 마 절대", "절대 {h}지 마", "{h}지는 마", "{h}진 마", "{h}지 마세요 제발", "{h}지 말라고",
        "{h}지 말랬지", "{h}지 마 부탁이야", "{h}지 마 지금", "{h}지 마 아직", "아직 {h}지 마", "{h}지 마 나중에", "{h}지 말자", "{h}지 말까",
        "{h}지 마 ㅠ", "{h}지 마.", "{h}지 마~~", "{h}지 마요 제발", "제발 {h}지 마", "{h}지 말아 줘 제발", "{h}지 마 이번엔", "지금은 {h}지 마",
        "{h}면 좋겠다", "{h}면 좋겠어 ㅋㅋ", "{h}려고 했는데", "{h}려고 했어", "{h}고 싶은데 ㅠ"]
# 말하다 그만둔 말: '불 꺼줘 아 아니다', '불 꺼줘 아니 잠깐', '불 꺼줘 취소'
stops = ["{c} 아 아니다", "{c} 아니 잠깐", "{c} 아니야", "{c} 취소", "{c}... 아니 하지 마", "{c} 아니 됐어", "{c} 잠깐만"]
cmds = ["불 꺼줘", "에어컨 켜줘", "크롬 닫아줘", "메일 보내줘", "방송 꺼줘", "5분 타이머 맞춰줘", "볼륨 줄여줘", "컴퓨터 꺼줘"]
bad, n = [], 0
for h, f in itertools.product(heads, negs):
    p = f.format(h=h)
    n += 1
    x = rule_understand(p)
    if not (x["intent"] in ("chat", "notyet", "help", "feedback") or (x["intent"], x["args"].get("op")) in READ):
        bad.append((p, x["intent"], x["args"]))
for c, f in itertools.product(cmds, stops):
    p = f.format(c=c)
    n += 1
    x = rule_understand(p)
    if not (x["intent"] in ("chat", "notyet", "help", "feedback") or (x["intent"], x["args"].get("op")) in READ):
        bad.append((p, x["intent"], x["args"]))
print(f"하지 말라는 말 {n}개, {len(bad)} acted")
for b in bad[:40]:
    print("  <--", b)
