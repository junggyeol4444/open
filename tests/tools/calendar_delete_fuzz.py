"""일정 지우기 말 26개를 가짜 달력에 넣어, 맞는 일정만 묻고 지우는지, '취소하지 마'·'취소할까?'·'치과 말고'에서 안 지우는지 본다.

    python tests/tools/calendar_delete_fuzz.py
"""
import sys, tempfile, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from tests.test_jarvis_more55 import EditCal
from tests.test_jarvis_more49 import ev
from jarvis.app import Jarvis
from jarvis.config import Config
from datetime import datetime, timedelta
c = Config(home=pathlib.Path(tempfile.mkdtemp())/"home"); c.parts.ollama_url="http://127.0.0.1:9"; c.proactive.think_minutes=0; c.parts.overlay=False; c.connect.highlight_hotkey=""
now = datetime.now().replace(second=0, microsecond=0)
tom = (now + timedelta(days=1)).replace(hour=15, minute=0)
def cal():
    return EditCal([ev("치과", tom, tom + timedelta(hours=1)), ev("팀 회의", tom + timedelta(hours=2), tom + timedelta(hours=3)),
                    ev("점심 약속", tom.replace(hour=12), tom.replace(hour=13)), ev("헬스", (tom + timedelta(days=2)).replace(hour=19), (tom + timedelta(days=2)).replace(hour=20))])
pos = {  # 말: 지워져야 할 제목들 (물음에 예라고 함)
    "치과 취소해줘": {"치과"}, "치과 일정 지워줘": {"치과"}, "내일 치과 취소": {"치과"}, "치과 예약 취소해": {"치과"}, "치과 빼줘": {"치과"},
    "팀 회의 취소해": {"팀 회의"}, "내일 3시 일정 취소해": {"치과"}, "내일 오후 5시 회의 취소": {"팀 회의"}, "점심 약속 취소해줘": {"점심 약속"},
    "헬스 일정 삭제해줘": {"헬스"}, "치과 일정 없애줘": {"치과"}, "치과랑 팀 회의 취소해": {"치과", "팀 회의"},
}
neg = ["치과 취소하지 마", "치과 취소할까?", "치과 취소해도 돼?", "치과 지우지 마", "치과 취소하면 안 돼", "치과 취소해야 하나", "치과 취소 안 해도 돼",
       "치과 말고 팀 회의 취소해", "치과 일정 알려줘", "치과 언제야", "치과 몇 시야", "내일 일정 뭐 있어", "취소", "치과 취소하는 법"]
bad = []
for t, want in pos.items():
    k = cal(); asked = []
    j = Jarvis(c, register_parts=False, ask=lambda q: asked.append(q) or True); j.registry.add(k)
    j.thinker.home_dir = __import__("pathlib").Path(__import__("tempfile").mkdtemp())   # 진짜 바탕 화면·문서에 폴더를 만들지 않게
    out = str(j.handle(t)).replace("\n", " / ")
    gone = {"치과", "팀 회의", "점심 약속", "헬스"} - {e["title"] for e in k.items}
    if gone != want or not asked:
        bad.append((t, sorted(gone), "asked" if asked else "NOT ASKED", out[:70]))
    j.close()
for t in neg:
    k = cal(); asked = []
    j = Jarvis(c, register_parts=False, ask=lambda q: asked.append(q) or True); j.registry.add(k)
    j.thinker.home_dir = __import__("pathlib").Path(__import__("tempfile").mkdtemp())   # 진짜 바탕 화면·문서에 폴더를 만들지 않게
    out = str(j.handle(t)).replace("\n", " / ")
    gone = {"치과", "팀 회의", "점심 약속", "헬스"} - {e["title"] for e in k.items}
    want = {"팀 회의"} if "말고 팀 회의" in t else set()
    if gone != want:
        bad.append((t, sorted(gone), out[:70]))
    j.close()
for b in bad: print(b)
print(len(pos) + len(neg), "tried;", len(bad), "wrong")
