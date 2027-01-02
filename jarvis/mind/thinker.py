"""생각 루프.

들어온 말 -> 이해(언어 부품, 없으면 규칙) -> 기억 꺼내기 -> 할 수 있는 행동 후보
-> 느린 지식으로 각 행동의 결과 예상 -> 가장 나은 행동 선택 -> 안전 장치 -> 실행
-> 실제 결과와 예상 비교(보상 신호) -> 빠른 기억에 기록 -> 대답.

- 빠른 길: 성공률 높은 기술(기술 기억)이 목표와 맞으면 그걸 바로 쓴다.
- 느린 길: 처음 보는 일이면 의도에 맞는 기본 행동을 고르고 결과를 지켜본다.
- 사용자가 "잘했어/틀렸어" 하면 바로 전 행동의 결과를 고쳐 적는다 -> 수면 때 배운다.
"""

from __future__ import annotations

import json
import logging
import re
import threading
import time
from pathlib import Path as _Path
from dataclasses import dataclass, field

from jarvis.core.part import Kind, PartUnavailable
from jarvis.core.registry import OverBudget, Registry
from jarvis.mind.episodic import EpisodicMemory
from jarvis.mind.knowledge import SlowKnowledge
from jarvis.mind.reward import RewardSystem
from jarvis.mind.skills import SkillLibrary
from jarvis.mind.understand import rule_understand, topic_of
from jarvis.mind.working_memory import WorkingMemory
from jarvis.safety.permissions import Gate

log = logging.getLogger(__name__)

import re as _re

# 화면을 가리키는 말 ("이거 뭐야", "지금 화면", "여기 이 버튼" 등)
_SCREEN_WORDS = _re.compile(r"(이거|이게|이건|요거|저거|여기|지금\s*화면|화면에|화면\s*속|이\s*창|이\s*버튼|이\s*에러|이\s*오류|이\s*글)")

BASE_ACTIONS = [
    "chat", "search_web", "read_web", "read_screen", "run_code", "write_code", "computer_task",
    "remember", "forget", "remind", "act", "browse", "schedule", "code_project", "learn",
    "mail", "calendar", "home", "weather", "briefing", "system", "find_file", "clipboard",
    "todo", "obs", "news", "selection", "page", "timer", "snapshot", "stream_chat", "discord", "youtube_chat",
    "highlight", "overlay", "game", "minecraft", "stream_report", "calc", "evening", "focus", "organize", "plugin", "screen_translate", "memo", "stream_prep", "recordings", "voice", "fx", "notice", "routine", "backup", "activity", "date_calc", "free_time", "pagewatch", "convert", "qr", "screen_copy", "thumbnail", "steam", "downloads", "window_layout", "files", "screen_record", "weekly", "schedule_image", "random", "cliphist", "snippet", "charcount", "worldtime", "live_setting", "wol", "chzzk_chat", "chzzk_channel", "youtube_stats", "discord_post", "zabbix", "selflm_status", "recall", "window_focus", "memory_view", "memory_fix", "agent_redo", "memory_restore", "style", "agent_resume", "screen_locate", "repeat", "window_snap", "snooze", "help", "nickname", "usage_stats", "window_list", "last_commands", "learned", "memory_replace", "remember_offer", "clock", "notyet", "worktime",
]


@dataclass
class Outcome:
    ok: bool
    text: str
    data: dict = field(default_factory=dict)


_CORRECTION = re.compile(r"^\s*(아니(야|요|라|고|지)?\b|아니[,.]|그게\s*아니(라|고)|그거\s*말고|틀렸(어|어요|잖아)|아닌데|잘못\s*(알|말|대답))")


def is_correction(text: str) -> bool:
    """바로 앞 대답을 고쳐 주는 말인지. '아니야'처럼 짧은 건 고칠 내용이 없어서 아님(그건 그냥 지적)."""
    t = text.strip()
    if not _CORRECTION.search(t):
        return False
    rest = _CORRECTION.sub("", t, count=1).strip(" ,.!?~")
    if re.match(r"(근데|그런데|그나저나|그건\s*그렇고)", rest):   # '아니 근데 ~' 는 말 돌리기
        return False
    if len(rest) < 4:
        return False
    from jarvis.mind.understand import rule_understand

    return rule_understand(rest).get("intent") in ("chat", "feedback", "remember_offer")   # '아니, 내 생일은 3월 5일이야'도 고친 말   # '아니, 메일 보여줘' 같은 새 부탁은 평소대로


def _timer_label(txt: str) -> str:
    """'라면 3분 타이머가 끝났어요.' -> '라면 3분 타이머' (목록·끄기 말에서)."""
    return re.sub(r"((가|이)\s*끝났어요|이에요)\.?$", "", str(txt)).strip() or str(txt)


def _dt_iso(s: str):
    from datetime import datetime as dt_

    return dt_.fromisoformat(s).replace(tzinfo=None)


def _dt_now():
    from datetime import datetime as dt_

    return dt_.now()


def overlaps(items: list[dict]) -> list[tuple[dict, dict]]:
    """시간이 겹치는 일정 쌍 (하루 종일 일정은 뺌). 끝과 시작이 딱 맞닿은 건 안 겹침."""
    evs = sorted((e for e in items if not e.get("all_day")), key=lambda e: e["start"])
    out = []
    for i, x in enumerate(evs):
        xe = _dt_iso(x["end"])
        for y in evs[i + 1:]:
            if _dt_iso(y["start"]) >= xe:
                break
            out.append((x, y))
    return out


_SELF = re.compile(r"^(나는|난|내가|저는|전|제가)\s|^(나|저)\s*(요즘|원래|보통|매일|항상)|^(나|저)\s+\S+.{0,20}(좋아해|싫어해|못\s*먹어|안\s*먹어)$")
_SELF_HINT = re.compile(r"(좋아해|좋아함|싫어해|싫어함|못\s*먹|안\s*먹|알레르기|매일|마다|항상|보통|주로|자주|원래|습관|취미|살아|다녀|일해|키워|타고\s*다)")


def is_self_statement(text: str) -> bool:
    """'난 매운 거 못 먹어', '나는 아침마다 커피 마셔' 같은 정결 님 자기 얘기 (물음·부탁은 아님)."""
    t = text.strip()
    if len(t) > 60 or re.search(r"(\?|뭐|어때|할까|해\s*줘|줘$|알려|찾아|보여|기억해)", t):
        return False
    return bool(_SELF.search(t)) and bool(_SELF_HINT.search(t))


def _small_talk(text: str) -> str:
    """언어 부품(Qwen)이 꺼져 있을 때도 짧은 인사·이름 물음에는 답함."""
    t = re.sub(r"^(자비스|jarvis)\s*[,야아]?\s*", "", text.strip(), flags=re.I).rstrip(".!?~ ")
    if not t or re.fullmatch(r"(야|저기|저기요|있잖아|여보세요|hey|hi)", t, re.I):
        return "네, 정결 님. 말씀하세요."
    table = [
        (r"^(hello|hi there|good morning)$", "안녕하세요, 정결 님."),
        (r"^(thanks|thank you|thx)$", "천만에요."),
        (r"^(새해\s*복\s*많이\s*(받아|받으세요|받아요|받아라)|해피\s*뉴\s*이어|happy\s*new\s*year|새해\s*축하(해|해요)?)\s*[!~.]*$", "새해 복 많이 받으세요, 정결 님. 올해도 옆에서 도울게요."),
        (r"^(stop|cancel|never\s*mind|quiet)$", "네, 알겠어요."),
        (r"^(응|ㅇㅇ|어|그래|좋아|오케이|ok|okay|ㅇㅋ)$", "네."),
        (r"^(아니|ㄴㄴ|아냐|싫어|no|nope)$", "알겠어요."),
        (r"^(ㅋ{2,}|ㅎ{2,}|하하+|헤헤|lol)$", "ㅎㅎ"),
        (r"^(음+|흠+|글쎄|어\.\.+|음\.\.+)$", "천천히 말씀하세요."),
        (r"^(너|넌|니|네|자비스)\s*(의\s*)?(이름|호출어)\s*(을|를)?\s*\S*\s*(으로|로)\s*(바꿔|바꿀|바꾸)", "부르는 말(호출어)은 설정 파일의 wake_words 에서 바꿀 수 있어요 (지금은 '자비스'). 자비스가 스스로 바꾸지는 않아요."),
        (r"(너|넌|니)\s*(이름|누구|뭐야|정체)|이름이\s*뭐", "저는 자비스예요. 정결 님 PC에서 돌아가는 비서예요."),
        (r"^(잘\s*자|굿\s*나잇|좋은\s*밤|자러\s*갈게)", "안녕히 주무세요, 정결 님."),
        (r"^(미안|미안해|죄송)", "괜찮아요."),
        (r"^(그만|그만해|됐어|조용히\s*해|쉿|멈춰)$", "네, 알겠어요."),
        (r"^(도와줘|도와\s*줘|어떻게\s*해|뭐\s*해야\s*돼)$", "무엇을 도와 드릴까요? '뭐 할 수 있어'라고 하시면 할 수 있는 걸 보여 드려요."),
        (r"^(안녕|하이|반가워)$", "안녕하세요, 정결 님."),
        (r"^(있어|있니|있냐|거기\s*있어|듣고\s*있어|들려|내\s*말\s*들려|살아\s*있어|깨어\s*있어)$", "네, 여기 있어요. 말씀하세요."),   # '자비스 있어?' (전에는 언어 부품이 꺼져 있다고만 했음)
        (r"^(뭐\s*해|뭐\s*하고\s*있어|뭐\s*하니)$", "정결 님 말씀 기다리고 있었어요. 무엇을 도와 드릴까요?"),
        (r"^(나\s*왔어|나\s*왔다|왔다)$", "어서 오세요, 정결 님."),
        (r"^(나\s*)?(잘게|잔다|자러\s*간다|이제\s*잘게)$", "안녕히 주무세요, 정결 님."),
        (r"^(수고했어|수고해|고생했어)", "정결 님도 수고하셨어요."),
        (r"^(너\s*)?(몇\s*살|나이가?\s*(어떻게|몇))", "저는 나이가 없어요. 정결 님 PC에서 돌아가는 프로그램이에요."),
        (r"^(너|넌|자비스)?\s*(는|은)?\s*(ai|AI|에이아이|인공\s*지능|로봇|기계|사람|인간|프로그램)\s*(이야|야|이에요|예요|맞아|이지|지|인가|임)?\s*[?？]?$", "저는 AI 비서 프로그램이에요. 사람이 아니에요. 정결 님 PC에서 돌아가요."),   # '너 AI야?' (전에는 언어 부품이 꺼져 있다고만 했음)
        (r"^(오늘도|오늘|내일도|우리)?\s*(화이팅|파이팅|힘내자|아자\s*아자)\s*[!~.]*$", "화이팅이에요, 정결 님."),
        (r"^(사랑해|좋아해)$", "고마워요. 정결 님을 돕는 게 제 일이에요."),
        (r"^(심심해|심심하다)$", "'오늘 뉴스 알려줘'나 '유튜브에서 ~ 찾아줘'처럼 시켜 보세요. 이야기 상대는 언어 부품(Ollama)이 켜져 있어야 할 수 있어요."),
        (r"^(농담\s*(해\s*줘|해줘|좀|하나)|재밌는\s*얘기\s*해\s*줘)", "농담을 지어내려면 언어 부품(Ollama)이 켜져 있어야 해요."),
        (r"^(오늘\s*)?(기분|컨디션)\s*(어때|좋아)", "저는 기분은 없지만 잘 돌아가고 있어요. 정결 님은 어떠세요?"),
        (r"^(너\s*|네\s*|니\s*|자비스\s*)?(이름|호출어|부르는\s*말)\s*(을|를|좀)?\s*(바꿔|바꿀|바꾸)", "부르는 말(호출어)은 설정 파일의 wake_words 에서 바꿀 수 있어요 (지금은 '자비스'). 자비스가 스스로 바꾸지는 않아요."),
        # 상태를 말하는 말: 하지는 않고 할 수 있는 말을 알려 줌 (짐작으로 기기를 움직이지 않음)
        (r"(방|여기|집)?\s*(이|가)?\s*(너무\s*)?(어두워|깜깜해)$", "불을 켤까요? '거실 불 켜줘'처럼 말씀해 주시면 켤게요."),
        (r"^(너무\s*)?(더워|덥다)$", "에어컨을 켤까요? '에어컨 켜줘'나 '에어컨 24도로 맞춰줘'라고 하시면 할게요."),
        (r"^(너무\s*)?(추워|춥다)$", "난방을 켤까요? '보일러 켜줘'나 '에어컨 1도 올려'라고 하시면 할게요."),
        (r"에어컨\s*(이|가)?\s*(너무\s*)?(세|세다|추워|차가워)$", "'에어컨 1도 올려'라고 하시면 1도 올릴게요."),
        (r"^(나\s*)?(나간다|나갈게|나갔다\s*올게|다녀올게)$", "다녀오세요. '불 다 꺼줘'라고 하시면 집 불을 끌게요."),
        (r"^(다녀왔어|왔어|집\s*왔어)$", "어서 오세요, 정결 님."),
        (r"^(너무\s*)?(시끄러워|시끄럽다)$", "소리를 줄일까요? '소리 줄여'나 '볼륨 30'이라고 하시면 바꿀게요."),
        (r"^(아니\s*)?(그거|그게|이거)\s*(말고|아니야|아니고)$|^아니\s*그게\s*아니(라)?$", "무엇을 원하시는지 한 번 더 말씀해 주세요. 바로 할게요."),
        (r"^(좀\s*)?(더\s*)?(친근하게|편하게|부드럽게)\s*(말해|해|해줘|말해줘)?$", "'반말해'라고 하시면 반말로, '짧게 말해'라고 하시면 짧게 할게요. '나를 형이라고 불러'처럼 부르는 말도 바꿀 수 있어요."),
        (r"^(나에\s*대해|날|나를)\s*(뭐|얼마나)\s*(알아|아니)\??$", "'나에 대해 뭐 기억해?'라고 하시면 정결 님이 알려 주신 것만 보여 드려요."),
        (r"^(너|자비스)\s*(는|은)?\s*(누가|누구가)\s*(만들었어|만든\s*거야|만들었니)\??$", "정결 님 깃허브 저장소(open)의 자비스 코드로 이 PC에서 돌아가요. 대화는 이 PC의 언어 부품(Ollama)으로 해요."),
        (r"^(너|자비스)\s*(는|은)?\s*인터넷\s*(돼|되니|돼\?|할\s*수\s*있어|연결돼)\S*\??$", "검색·뉴스·환율은 인터넷에서 가져와요. 대화는 이 PC의 언어 부품(Ollama)으로 해요."),
        (r"^(너|자비스)\s*(는|은)?\s*기억(력)?\s*(좋아|잘\s*해|하니|해\?)\S*\??$", "'~ 기억해'라고 하신 것만 이 PC에 남겨요. '나에 대해 뭐 기억해?'로 보고, '2번 기억 잊어줘'로 숨길 수 있어요."),
        (r"^(너|자비스)\s*(는|은)?\s*(지금\s*)?뭐\s*(하고\s*있어|해|하니)\??$", "정결 님 말씀을 기다리고 있어요. '예약된 거 뭐 있어'라고 하시면 정해 둔 일을 보여 드려요."),
        (r"^(자비스\s*)?(업데이트|업뎃|새\s*버전)\s*(해|해줘|해\s*줘|하자|확인|확인해\S*|있어|있나|나왔어)?\s*\??$", "업데이트는 자비스가 스스로 하지 않아요. 새 소스를 받은 뒤 install.ps1 을 다시 실행해 주세요."),
        (r"^(너\s*)?(좀\s*)?(재시작|다시\s*시작|껐다\s*켜)\S*$", "스스로 다시 켜지는 못해요. 채팅 창에 '/끝'이라고 하신 뒤 run.bat 을 다시 실행해 주세요."),
        (r"^(운동|산책|헬스|조깅)\s*(하러\s*)?(다녀올게|갔다\s*올게|하고\s*올게|간다|갈게)$", "다녀오세요. 오래 걸리면 '1시간 뒤에 알려줘'처럼 맞춰 드릴게요."),
        (r"^(샤워|씻고|밥\s*먹고|화장실)\s*(하고\s*)?(올게|오겠다|다녀올게)$", "다녀오세요."),
        (r"^(물|약|밥)\s*(마셨어|먹었어|챙겼어)$", "잘하셨어요. 정해서 알려 드리길 바라면 '두 시간마다 물 마시라고 알려줘'처럼 말씀해 주세요."),
        (r"^(출근\s*)?준비\s*(다\s*)?(됐어|끝났어|했어)$", "좋아요. '출근길 날씨'나 '오늘 일정'을 물어보시면 알려 드려요."),
        (r"^(공부|일|작업)\s*(시작|시작할게|시작한다)$", "힘내세요. '25분 집중'이라고 하시면 집중 시간을 재 드려요."),
        (r"^(점심|저녁|아침|야식)\s*(뭐\s*먹지|뭐\s*먹을까|추천\s*해\s*줘|추천해줘)$", "메뉴를 같이 고르려면 언어 부품(Ollama)이 켜져 있어야 해요. '네이버에서 근처 맛집 찾아줘'라고 하시면 네이버 검색을 열어 드려요."),
        (r"^(일어났어|깼어)$", "좋은 아침이에요. '오늘 뭐 해야 돼'라고 하시면 오늘 일정과 할 일을 알려 드려요."),
        (r"^(출근했어)$", "출근하셨네요. 오늘도 힘내세요."),
        (r"^(퇴근할게|퇴근한다|퇴근했어)$", "수고하셨어요, 정결 님."),
        (r"^(배고파|배고프다)$", "식사 챙기세요. '점심 뭐 먹지'는 언어 부품이 켜져 있어야 같이 고를 수 있어요."),
        (r"^(아\s*)?(너무\s*|진짜\s*|오늘\s*)?(피곤해|피곤하다|졸려|졸리다|힘들어|힘들다|지친다|지쳤어)(\s*ㅠ+|\s*ㅜ+)?$", "조금 쉬어 가세요. '30분 동안 말 걸지 마'라고 하시면 그동안 조용히 있을게요."),
        (r"^(내일\s*)?(일찍|새벽에)\s*일어나야\s*(돼|해|하는데)$", "몇 시에 깨워 드릴까요? '6시에 깨워줘'처럼 말씀해 주세요."),
        (r"^(회의|약속)\S*\s*(늦을\s*것\s*같아|늦겠다|늦어)$", "알릴 분이 있으면 '김팀장한테 늦는다고 메일 보내줘'처럼 말씀해 주세요 (주소가 있어야 해요)."),
    ]
    for pat, say in table:
        if re.search(pat, t):
            return say
    return ""


_YES = re.compile(r"^(응|어|네|예|그래|좋아|기억해|기억해\s*줘|ㅇㅇ|ㅇ|그래\s*줘|부탁해)\s*[.!~]?$")
_NO = re.compile(r"^(아니|아니야|아뇨|됐어|괜찮아|하지\s*마|싫어|ㄴㄴ)\s*[.!~]?$")


class Thinker:
    def __init__(
        self,
        registry: Registry,
        memory: EpisodicMemory,
        knowledge: SlowKnowledge,
        reward: RewardSystem,
        skills: SkillLibrary,
        gate: Gate,
        working: WorkingMemory,
        agent_max_steps: int = 15,
        code_max_tries: int = 3,
    ) -> None:
        self.reg = registry
        self.memory = memory
        self.knowledge = knowledge
        self.reward = reward
        self.skills = skills
        self.gate = gate
        self.wm = working
        self.last_action_episode: int | None = None
        self.last_code: str | None = None
        self.last_elements: list = []
        self.last_input_time = time.time()
        self.code_max_tries = code_max_tries
        from jarvis.mind.agent import BrowserAgent, ComputerAgent

        self.agent = ComputerAgent(registry, gate, memory, agent_max_steps)
        self.agent.on_step = lambda line: self.gate.notify(line)   # 걸음마다 채팅 창에 알림
        self.browser_agent = BrowserAgent(registry, gate, memory, agent_max_steps)
        self.backups_dir = None  # app 이 정해 줌
        self.data_dir = None     # app 이 정해 줌 (배움 재료 창고)
        self.learner = None      # app 이 정해 줌 (인터넷 스스로 학습)
        self.stream_cb = None    # 채팅 창이 정해 줌: 대답을 글자씩 보내기
        self.last_backup: str = ""
        self.last_mails: list[dict] = []   # 마지막으로 보여 준 메일 목록 ("2번 메일 읽어줘")
        self.last_events: list[dict] = []  # 마지막으로 보여 준 일정 목록
        self.last_files: list = []         # 마지막으로 찾아 준 파일 목록 ("2번 파일 읽어줘")
        self.last_todos: list = []         # 마지막으로 보여 준 할 일 목록 ("2번 할 일 끝냈어")
        self.carry: str = ""               # 여러 일 한 번에: 앞 단계 결과 (다음 단계 재료)
        self.file_roots = None             # 파일 찾기 폴더 (None 이면 바탕 화면·다운로드·문서 등)
        self.clipboard_reader = None       # 시험용으로 바꿔 끼움
        self.last_private = False
        self.last_chat_shown = ("", [])
        self.foreground_reader = None      # 시험용으로 바꿔 끼움
        self.screen_grabber = None         # 시험용으로 바꿔 끼움
        self.app = None                    # app 이 정해 줌 (상황 보고)

    # --- 이해 ------------------------------------------------------------
    def _part(self, kind: Kind):
        try:
            return self.reg.get(kind)
        except (PartUnavailable, OverBudget) as e:
            log.info("부품 못 씀: %s", e)
            return None

    def _home_by_name(self, text: str) -> dict | None:
        """'Kitchen Lights 꺼줘' 처럼 기기 종류 말이 없어도 연결한 기기 이름이면 스마트홈으로."""
        import re as re_

        scene = bool(re_.fullmatch(r"\s*\S{1,10}\s*모드\s*(켜\S*|실행\S*|해\s*줘|로\s*해\S*|시작\S*)?\s*", text))   # '외출 모드': 홈어시스턴트 장면·스크립트
        if not scene and not re_.search(r"(켜|꺼|끄|열어|닫아|잠가|잠궈|틀어)", text):
            return None
        if re_.search(r"(지\s*(마|말)|안\s*\S{1,6}(아|어|여|해)?도|면\s*(안|어떡|큰일)|야\s*(하나|할까|돼|될까|되나)|도\s*(돼|될까|되나|괜찮)|[?？]|빼고|말고|제외|"
                      r"(더우|추우|어두우|밝으|습하|건조하|비\s*오|눈\s*오|넘으)면|는\s*(법|방법)|어떻게|혹시)", text):
            return None   # 하지 말라는 말·묻는 말·조건 말은 이름만 보고 기기를 움직이지 않음 ('에어컨 켜지 말고 그냥 둬'가 에어컨을 켰음)
        try:
            hub = self.reg.get(Kind.HOME) if self.reg.has(Kind.HOME) else None
        except Exception:
            hub = None
        if hub is None:
            return None
        from jarvis.mind.understand import _HOME_VERB

        phrase = _HOME_VERB.sub("", text).strip(" .,을를")
        if scene:
            phrase = re_.sub(r"\s*(로|으로)?\s*(시작|실행)\S*$", "", phrase).strip()
        try:
            found, _ = hub.find(phrase)
            if scene and not found:
                phrase = re_.sub(r"\s*모드$", "", phrase)
                found, _ = hub.find(phrase)
        except Exception:
            return None
        if not found or (scene and not all(d.kind in ("scene", "script") for d in found)):
            return None
        action = "off" if re_.search(r"(꺼|끄|닫아|잠가|잠궈)", text) else "on"
        return {"intent": "home", "goal": text, "topic": "스마트홈", "feedback": 0,
                "args": {"op": "act", "device": phrase, "action": action, "value": None}}

    def understand(self, text: str) -> dict:
        u = rule_understand(text)
        if u["intent"] == "remember_offer" and u["args"].get("subject"):   # '내 차는 소나타야': 같은 주제 기억이 있으면 바꿀지 물음
            subj, said = u["args"]["subject"], u["args"]["text"]
            pat = re.compile(re.escape(subj).replace("\\ ", "\\s*") + r"\s*(은|는|이|가)\s")
            old = next(((fid, txt) for fid, _, txt in self.memory.fact_rows(limit=200)
                        if pat.search(re.sub(r"^\[[^\]]*\]\s*", "", txt) + " ")), None)
            if old is not None:
                if re.sub(r"^\[[^\]]*\]\s*", "", old[1]).strip() == said.strip():
                    return {**u, "intent": "memory_replace", "args": {"same": True, "old": old[1]}}
                return {**u, "intent": "memory_replace", "args": {"id": old[0], "old": old[1], "new": said}}
            return u
        if u["intent"] == "chat" and self.last_elements:   # '확인 눌러': 방금 본 화면에 그 이름이 하나만 있으면 누름
            m = re.match(r"^(.{1,12}?)\s*(을|를)?\s*(눌러|클릭)\S*$", text.strip())
            if m:
                key = m.group(1).replace(" ", "").lower()
                hits = [e for e in self.last_elements if key and key in str(e.name).replace(" ", "").lower()]
                if len(hits) == 1:
                    return {**u, "intent": "act", "args": {"op": "click_named", "name": m.group(1).strip()}}
        lh = getattr(self, "last_home", None)
        lc_ = getattr(self, "last_ctx", None)
        if lh and time.time() - lh[0] <= 600 and u["intent"] in ("chat", "act", "feedback") \
                and lc_ and lc_[0] == "home" and time.time() - lc_[3] < 600:   # 바로 앞에 한 일이 집 기기일 때만 (이어 말하기와 같은 10분)   # 바로 앞(10분 안)에 켜거나 끈 집 기기에 이어서 하는 짧은 말
            s_ = re.sub(r"[.!~?…]+$", "", text.strip())
            last_dev = str(lh[1].get("name") or "")
            mr = re.fullmatch(r"(다시|도로|반대로)\s*(켜|꺼)?\s*(줘|줄래|주세요)?", s_)
            if mr and (mr.group(2) or mr.group(1) == "반대로"):   # '다시 켜', '반대로' (전에는 화면 조작으로 갔음)
                act_ = ("on" if mr.group(2) == "켜" else "off") if mr.group(2) else ("off" if lh[2] == "on" else "on")
                return {**u, "intent": "home", "args": {"op": "act", "device": last_dev, "action": act_, "value": None}}
            _rooms = r"(거실|안방|작은\s*방|큰\s*방|부엌|주방|화장실|욕실|현관|서재|침실|베란다|아이\s*방|옷\s*방)"
            md = re.fullmatch(_rooms + r"\s*도\s*(좀\s*)?(켜|꺼)?\s*(줘|줄래|주세요)?", s_) or re.fullmatch(r"(?:아니\s*,?\s*)" + _rooms + r"(\s*(으로|로|거|꺼|것))?", s_)
            if md and last_dev:   # '거실 불 켜' 다음 '안방도' -> '안방 불 켜', '아니 안방' -> 안방 불 (전에는 대화)
                base = re.sub(r"^" + _rooms + r"\s*", "", last_dev).strip() or last_dev
                vb = md.group(3) if md.re.pattern.startswith(_rooms) else None
                act_ = ("on" if vb == "켜" else "off") if vb else lh[2]
                if act_ in ("on", "off"):
                    return {**u, "intent": "home", "args": {"op": "act", "device": f"{re.sub(chr(92) + 's+', ' ', md.group(1))} {base}", "action": act_, "value": None}}
        if u["intent"] == "chat":   # '5분만 더': 방금(10분 안) 알림이 울렸을 때만 그 알림을 미룸 (전에는 대화로 갔음)
            sn = re.fullmatch(r"(?:(\d{1,2})\s*분|(조금|좀|쪼금|잠깐))\s*만\s*(더)?\s*(잘게|자자|잘래|잘\s*거야|더\s*잘게|미뤄\s*줘|미뤄줘|있다가)?\s*",
                              re.sub(r"[.!~?…]+$", "", text.strip()))
            last = getattr(self.memory, "last_fired", None)
            if sn and last and time.time() - last[1] <= 600:
                return {**u, "intent": "snooze", "args": {"minutes": int(sn.group(1)) if sn.group(1) else 5}}
        if u["intent"] == "chat":   # '장보기 다 했어', '계란 샀어', '보고서 다 썼어': 남은 할 일 이름과 하나만 맞으면 끝낸 걸로
            mn = re.fullmatch(r"(\d{1,2})\s*번\s*(은|도)?\s*(끝|끝냈어|끝났어|했어|다\s*했어|완료|완료했어|체크|지워|지워줘|빼|빼줘)", text.strip().rstrip(".!? "))
            if mn and time.time() - getattr(self, "last_todos_time", 0.0) < 600 \
                    and getattr(self, "last_todos_time", 0.0) >= getattr(self, "last_timer_ids", ([], 0.0))[1]:   # 할 일 목록을 본 뒤 '1번 끝'
                return {**u, "intent": "todo", "args": {"op": "drop" if re.search(r"(지워|빼)", mn.group(3)) else "done", "number": int(mn.group(1))}}
            m = re.match(r"^(.{1,30}?)\s*(은|는|을|를|도)?\s*(다\s*)?(했|끝냈|끝났|완료했|마쳤|샀|썼|보냈|냈|읽었|정리했|치웠|만들었|갔다\s*왔|다녀왔|끝$|완료$|다\s*함$)\S*$", text.strip())
            if m and m.group(1).strip():
                key = m.group(1).strip().replace(" ", "")
                rows = [r for r in self.memory.todos() if key in str(r[1]).replace(" ", "")]
                if len(rows) > 1 and len({str(r[1]).replace(" ", "") for r in rows}) == 1:
                    rows = rows[:1]   # 같은 이름이 두 줄이면 먼저 넣은 것
                if len(rows) == 1:
                    return {**u, "intent": "todo", "args": {"op": "done_id", "id": rows[0][0], "text": rows[0][1]}}
            m = re.fullmatch(r"(.{1,30}?)\s*(은|는|을|를)?\s*(지워|지워줘|빼|빼줘|빼 줘|지워 줘)", text.strip().rstrip(".!? "))
            if m and m.group(1).strip():   # '빨래 지워': 남은 할 일 이름과 하나만 맞으면 '뺀 일'로 (지우지 않음, 전에는 대화로 갔음)
                key = m.group(1).strip().replace(" ", "")
                rows = [r for r in self.memory.todos() if key in str(r[1]).replace(" ", "")]
                if len(rows) == 1:
                    return {**u, "intent": "todo", "args": {"op": "drop_name", "name": m.group(1).strip()}}
            m = re.match(r"^(.{1,30}?)\s*(은|는|을|를)?\s*((?:오늘|내일|모레|이번\s*주|다음\s*주)?\s*(?:[월화수목금토일]요일|오늘|내일|모레|\d{1,2}\s*월\s*\d{1,2}\s*일))\s*까지\S*$", text.strip())
            if m:   # '보고서 쓰기 내일까지': 그 이름 할 일이 하나면 기한
                key = m.group(1).strip().replace(" ", "")
                rows = [r for r in self.memory.todos() if key and key in str(r[1]).replace(" ", "")]
                if len(rows) == 1:
                    return {**u, "intent": "todo", "args": {"op": "set_due", "number": 0, "name": m.group(1).strip(), "when": m.group(3).strip()}}
        if u["intent"] in ("chat", "feedback", "briefing"):   # '퇴근': 가르쳐 준 말이면 그 루틴 (그 말만 했을 때)
            from jarvis.mind import routine as rt_

            try:
                ph = rt_.load(self.data_dir).get("phrases", {})
            except Exception:
                ph = {}
            said = re.sub(r"[\s.!~?？]+$", "", text.strip())
            if said in ph:
                return {**u, "intent": "routine", "args": {"op": "run", "name": said}}
            bare = re.fullmatch(r"(.{1,12}?)\s*모드\s*(켜|켜\s*줘|켜줘|실행\S*|시작\S*|해\s*줘|해줘|로\s*바꿔\S*|로\s*해\S*)?", said)
            if bare and bare.group(1).strip() in ph:   # '퇴근 모드' (가르친 말이 '퇴근'일 때, 전에는 대화로 감)
                return {**u, "intent": "routine", "args": {"op": "run", "name": bare.group(1).strip()}}
            if bare and u["intent"] == "chat" and re.fullmatch(r"[가-힣A-Za-z ]{1,8}", bare.group(1).strip()) and self._home_by_name(text) is None:
                nm_ = bare.group(1).strip()   # '외출 모드': 그런 루틴·장면이 없으면 가르치는 법을 알려 줌 (전에는 대화로 감)
                ra_ = "이라고" if "가" <= nm_[-1] <= "힣" and (ord(nm_[-1]) - 0xAC00) % 28 else "라고"
                return {**u, "intent": "notyet", "args": {"say": f"'{nm_}' 루틴이 없어요. '{nm_}{ra_} 하면 불 끄고 음소거'처럼 가르쳐 주시면 다음부터 '{nm_} 모드'로 한 번에 할게요. 지금은 아무것도 하지 않았어요."}}
        if u["intent"] == "routine" and u["args"].get("op") == "run" and re.search(r"모드", text):   # '외출 모드 켜줘': 루틴이 없으면 같은 이름의 스마트홈 장면
            from jarvis.mind import routine as rt_

            try:
                have = rt_.norm(u["args"].get("name", "")) in rt_.load(self.data_dir).get("routines", {})
            except Exception:
                have = False
            if not have:
                h = self._home_by_name(text)
                if h is not None:
                    return h
        if u["intent"] in ("chat", "act"):
            h = self._home_by_name(text)
            if h is not None:
                return h
        if u["intent"] == "chat" and self.agent.last_stopped is not None \
                and re.search(r"(아까|방금|하던)\s*(하던)?\s*(거|것|일)\S*\s*(이어서|계속|마저)", text):
            u = {**u, "intent": "agent_resume", "args": {}}   # 멈춘 화면 조작이 있을 때만 '하던 거 이어서'를 그 뜻으로
        # 규칙으로 분명히 잡힌 건 그대로 쓰고, 애매한 대화만 언어 부품에게 맡긴다
        if u["intent"] != "chat":
            return u
        lang = self._part(Kind.LANGUAGE)
        if lang is None:
            return u
        try:
            got = lang.call(mode="understand", text=text)
            got.setdefault("goal", text)
            got.setdefault("topic", topic_of(text))
            got.setdefault("args", {})
            got.setdefault("feedback", 0)
            return got
        except Exception as e:
            log.info("언어 부품 이해 실패, 규칙 사용: %s", e)
            return u

    # --- 메인 ------------------------------------------------------------
    def plan_steps(self, text: str) -> list[str]:
        from jarvis.mind.plan import looks_multi, split_rules, split_with_lang

        if not looks_multi(text):
            return []
        steps = split_rules(text)
        if steps:
            return steps
        if rule_understand(text)["intent"] not in ("chat",):
            return []  # 규칙으로 할 일 하나로 분명히 잡히면 나누지 않는다
        lang = self._part(Kind.LANGUAGE)
        return split_with_lang(text, lang) if lang is not None else []

    _SECRET = re.compile(r"(비밀\s*번호|비번|암호|패스워드|password|pin\s*번호|핀\s*번호|카드\s*번호|계좌\s*번호|주민\s*(등록)?\s*번호|otp|인증\s*번호)", re.I)

    def handle(self, text: str) -> str:
        if not str(text or "").strip():   # 빈 말은 기록하지 않고 답만
            return "네, 정결 님. 말씀하세요."
        if self._SECRET.search(text) and (re.search(r"(기억|저장|적어|메모|외워|남겨)", text)
                                          or re.search(r"(비밀\s*번호|비번|암호|패스워드|password|pin|핀\s*번호|카드\s*번호|계좌\s*번호|otp|인증\s*번호)\s*(은|는|이|가|:)\s*\S+", text, re.I)):
            # 비밀은 기억·대화 기록에 남기지 않음 (비밀 보관함에만)
            return ("비밀번호 같은 비밀은 기억에 남기지 않아요 (이 말도 기록하지 않았어요). "
                    "연결.bat 의 비밀 보관함에 넣으시거나, 비밀번호 관리 프로그램을 써 주세요.")
        from jarvis.mind.plan import drop_corrected, drop_leave

        text = drop_corrected(text)   # '에어컨 켜줘? 아니 꺼줘': 고쳐 말한 쪽만
        text = drop_leave(text)   # '에어컨은 그대로 두고 불 꺼': 그대로 두라는 쪽은 버림 (전에는 에어컨을 껐음)
        steps = self.plan_steps(text)
        if len(steps) < 2:
            return self.handle_one(text)
        self.memory.add("user", text, meta={"intent": "plan", "steps": steps})
        out = self.run_steps(steps, f"할 일 {len(steps)}개를 차례로 할게요.")
        self.last_steps = list(steps)   # '방금 한 거 루틴으로 저장'
        return out

    def run_steps(self, steps: list[str], head: str) -> str:
        """차례로 하나씩 (조각마다 안전 장치를 따로 거침). 앞 조각이 실패하면 멈춤."""
        outs = [head]
        prev = ""
        opened = False
        for i, step in enumerate(steps, 1):
            self.carry = prev
            self._in_steps = True
            tm = re.fullmatch(r"['\"“]?(.+?)['\"”]?\s*(이?라고)?\s*(을|를)?\s*(써|적어|입력해|쳐)\s*(줘|주세요)?", step.strip()) if opened else None
            try:
                if tm:   # '메모장 열고 오늘 할 일 쓰고 저장해': 연 창에 쓰는 것 (할 일 목록 보기가 아님)
                    o = self._do_act({"op": "type", "text": tm.group(1).strip()}, {}, step) \
                        if self.gate.allow("act", f"글 입력: {tm.group(1).strip()[:40]}") else Outcome(False, "알겠어요, 그 일은 하지 않을게요.")
                    r = o.text
                    self.last_action_episode = self.memory.add("action", step, "act", 0.5, 1.0 if o.ok else 0.0, 0.0, 0.5,
                                                               meta={"text": step, "result": r[:500], "goal": step})
                    self.memory.add("assistant", r)
                else:
                    r = self.handle_one(step)
            finally:
                self.carry = ""
                self._in_steps = False
            ep = self.memory.get(self.last_action_episode) if self.last_action_episode else None
            ok = bool(ep and (ep.actual or 0) >= 0.5)
            outs.append(f"{i}. {step}\n{r}")
            iu = rule_understand(step)
            opened = ok and iu["intent"] == "act" and iu["args"].get("op") in ("open_app", "open_url")

            def _read(u_):
                return u_["intent"] in ("weather", "news", "search_web", "time") or (
                    u_["intent"] in ("calendar", "mail", "timer", "todo") and u_["args"].get("op") in ("list", "recent", "find", "next", "first", "last", "count", "day", "from", "flagged"))
            if not ok and i < len(steps) and _read(iu) and _read(rule_understand(steps[i])):   # 보기만 하는 일끼리만 (앞 결과를 쓰는 일은 멈춤)
                outs.append(f"({i}번은 보기만 하는 일이라 다음 것을 이어서 해요.)")   # '날씨 알려주고 일정도 알려줘'
                prev = r
                continue
            if not ok and iu["intent"] in ("act", "system") and iu["args"].get("op") == "close_app" and "실행 중이지 않아요" in str(r):
                outs.append(f"({i}번은 이미 꺼져 있어서 다음 것을 이어서 해요.)")   # '크롬 닫고 메모장 열어'에서 크롬이 안 켜져 있을 때
                prev = r
                continue
            if not ok:
                if i < len(steps):
                    outs.append(f"{i}번이 제대로 안 돼서 나머지({', '.join(steps[i:])})는 하지 않았어요.")
                break
            prev = r
        return "\n\n".join(outs)

    last_chat = None   # (정결 님 말, 자비스 대답, 시각): 바로 다음에 고쳐 주시면 다시 대답
    pending_remember = None   # (기억할지 물어본 정결 님 말, 시각)

    said_now = None    # (이번 말, 시각)
    said_before = None   # (바로 앞에 하신 말, 시각): '방금 말한 거 기억해줘'

    def handle_one(self, text: str) -> str:
        """별명('큰 불' -> '거실 불')을 바꿔 알아들을 수 있으면 바꿔서 처리하고, 바꾼 것을 덧붙여 알림."""
        from jarvis.mind import nicknames
        from jarvis.mind.understand import _casual

        text = _casual(text.strip()) or text   # '두 시간 뒤에 에어컨 꺼줘' -> '2시간 뒤에 …' (처리하는 쪽이 모두 같은 말을 보게)

        used = []
        if self.data_dir is not None and nicknames.parse(text) is None:
            names = nicknames.active(self.data_dir)
            if names:
                new, used = nicknames.apply(text, names)
                if used:
                    oi, ni = rule_understand(text)["intent"], rule_understand(new)["intent"]
                    if ni == "chat" or (oi != "chat" and ni != oi):
                        used = []   # 바꿔도 못 알아듣거나 뜻이 달라지면 원래 말 그대로
                    else:
                        text = new
        self.fu_note = ""
        fu = self._follow_up(text)
        if fu:   # '안방도' -> '안방 불 켜줘' (앞 말에 이어서)
            text = fu
        out = self._handle_one(text)
        if fu and not out.startswith("("):
            out += f"\n(앞 말에 이어서 '{fu}'로 알아들었어요)" + (f"\n{self.fu_note}" if self.fu_note else "")
        if used:
            out += "\n(별명: " + ", ".join(f"'{a}' = {b}" for a, b in used) + ")"
        return out

    def _follow_up(self, text: str) -> str | None:
        """바로 앞(3분 안) 명령에 이어서 하는 짧은 말을 온전한 말로 바꿈. 못 바꾸면 None."""
        ctx = getattr(self, "last_ctx", None)
        if not ctx or time.time() - ctx[3] > 180:
            return None
        intent, args, prev, _ = ctx
        ids = getattr(self, "last_timer_ids", ([], 0.0))
        mt = re.fullmatch(r"(\d{1,2})\s*번\s*(은|도|것도|거)?\s*(꺼|꺼줘|꺼\s*줘|취소|취소해|취소해\s*줘|지워|지워줘|없애|없애줘)", text.strip().rstrip(".!? "))
        if mt and ids[0] and time.time() - ids[1] < 600 and ids[1] > getattr(self, "last_todos_time", 0.0):
            return f"{mt.group(1)}번 타이머 꺼"   # 타이머 목록을 본 뒤 '3번 꺼' (전에는 '3번'이라는 프로그램을 닫으려 했음)
        if intent == "home" and re.fullmatch(r"((방금|아까)\s*(거|것|그거)\s*)?(취소|되돌려|되돌려\s*줘|취소해\s*줘|취소해)", text.strip().rstrip(".!? ")):
            return "방금 거 되돌려"   # 집 기기 바로 뒤의 '방금 거 취소'는 Ctrl+Z 가 아니라 그 기기 되돌리기
        pointing = bool(re.match(r"^(그거|그것|이거|그것도)\s", text.strip())) and intent == "home"   # '그거 다시 꺼줘'
        pointing = pointing or (intent == "home" and bool(re.match(r"^밝기\s", text.strip()))
                                and bool(re.search(r"(불|조명|전등|등|램프|스탠드|라이트|light)", str(args.get("device", "")), re.I)))   # 에어컨 뒤 '밝기 70으로'는 화면 밝기
        pointing = pointing or (intent == "calendar" and bool(args.get("word")) and bool(re.match(r"^(그거|그것|그\s*일정|그\s*약속|거기)\s", text.strip())))
        pointing = pointing or (intent not in ("agent", "browse", "agent_redo") and bool(re.fullmatch(r"(방금|아까)\s*(한\s*)?(거|것)\s*(다시|한\s*번\s*더)\s*(해|해\s*줘|해줘)?", text.strip().rstrip(".!? "))))
        if intent == "home" and args.get("device") and re.match(r"^(그거|그것|걔)\s*(은|는)?\s*(몇\s*도|상태|켜져|꺼져|어때)", text.strip()):
            return re.sub(r"^(그거|그것|걔)\s*(은|는)?\s*", str(args["device"]) + " ", text.strip(), count=1)   # 그거 몇 도야   # 불 바로 뒤 '밝기 30으로'는 그 불 (화면 밝기가 아님)
        dm = re.fullmatch(r"((?:\d{1,4}\s*시간\s*(?:\d{1,4}\s*분\s*)?|\d{1,4}\s*분\s*)(?:뒤|후|있다가)\s*(?:에)?)\s*(다시\s*)?(꺼|켜)\S*", text.strip().rstrip(".!? "))
        if intent == "home" and args.get("device") and isinstance(args.get("device"), str) and dm:
            return f"{dm.group(1)} {args['device']} {dm.group(3)}줘"   # 에어컨 켠 뒤 '1시간 뒤에 꺼줘'
        mr_ = re.fullmatch(r"(좀\s*|조금\s*|한\s*번\s*)?(더|좀\s*더|조금\s*더)\s*(올려|높여|키워|밝게|내려|낮춰|줄여|어둡게)\s*(줘|봐|봐\s*줘)?", text.strip().rstrip(".!? "))
        if mr_ and intent == "home" and str(args.get("action", "")).endswith("_step") and isinstance(args.get("value"), (int, float)):
            up_ = mr_.group(3) in ("올려", "높여", "키워", "밝게")
            dev_ = str(args.get("device") or "")
            n_ = abs(args["value"])
            if args["action"] == "temp_step":   # '에어컨 1도 올려' 다음 '더 올려': 같은 만큼 한 번 더 (전에는 '에어컨 더 올려'로 바꿔 에어컨을 켰음)
                return f"{dev_} {n_:g}도 {'올려' if up_ else '내려'}"
            if args["action"] == "brightness_step":
                return f"{dev_} {'밝게' if up_ else '어둡게'}"
        if not pointing and rule_understand(text)["intent"] not in ("chat", "feedback"):
            return None
        t = re.sub(r"^(아니|아냐|아니야)\s*,?\s*", "", text.strip().rstrip("?.!~ "))
        if re.fullmatch(r"(다시|한\s*번\s*더|또)\s*(해|해\s*줘|해줘|해\s*봐)?|(그거|그것|방금\s*(한\s*)?거)\s*(다시|한\s*번\s*더)(\s*(해|해\s*줘|해줘|해\s*봐))?", t):
            return prev   # '다시 해', '그거 다시', '방금 한 거 다시 해': 앞 명령 그대로 (묻는 일은 다시 물음)
        mo = re.fullmatch(r"(\d{1,2}|첫|두|세|네|다섯)\s*(번째|번\s*째|번)\s*(거|것|꺼)?\s*(도)?\s*(읽어|읽어\s*줘|읽어줘|열어|열어줘|보여\s*줘|보여줘)", t)
        if intent == "mail" and mo:   # 메일 목록·읽기 바로 뒤 '두 번째 거 읽어'
            n = {"첫": 1, "두": 2, "세": 3, "네": 4, "다섯": 5}.get(mo.group(1)) or int(mo.group(1))
            return f"{n}번 메일 읽어줘"
        if intent == "mail" and re.fullmatch(r"(그거|그것|그\s*메일|이거|이\s*메일|방금\s*거)\s*(을|를)?\s*(좀\s*)?(요약|요약해\S*|정리해\S*|세\s*줄로\S*)", t):
            return "방금 메일 요약해줘"
        if intent == "calendar" and args.get("word"):   # '팀 회의 언제야' 다음 '그거 30분 미뤄줘', '거기 몇 시에 끝나'
            m = re.match(r"^(그거|그것|그\s*일정|그\s*약속|거기)\s*(은|는|을|를)?\s+(.+)$", t)
            if m:
                return f"{args['word']} 일정 {m.group(3)}"
        if intent == "home" and args.get("device"):
            from jarvis.parts.home import KIND_WORDS

            dev = str(args["device"])
            kinds = [w for ws in KIND_WORDS.values() for w in ws]
            mc = re.fullmatch(r"(?:그게\s*아니라|그거\s*말고|그거\s*아니고|그거\s*아니라)?\s*(.{1,15}?)\s*(이야|야|요|말이야|말야|라고)?", t)
            if re.match(r"^(아니|아냐|아니야)", text.strip()) and mc and dev in prev and any(w in mc.group(1).lower() for w in kinds) \
                    and not re.search(r"(켜|꺼|끄|열|닫|잠|올려|내려|맞춰|\d)", mc.group(1)) and mc.group(1).strip() != dev:
                self.fu_note = f"{dev}은(는) 그대로 뒀어요."   # 앞 기기는 그대로 둠 (추측해서 되돌리지 않음)
                return prev.replace(dev, mc.group(1).strip(), 1)   # '거실 불 꺼줘' 뒤 '아니 그게 아니라 안방 불' -> '안방 불 꺼줘'
            m = re.fullmatch(r"(.{1,10}?)\s*(도|두)", t)
            if m and dev in prev and not re.search(r"\d", m.group(1)) and not re.search(r"(온|습|각|정|속|농|강|밝기)$", m.group(1).strip()):   # '안방도': 같은 것을 다른 기기에
                other = m.group(1).strip()
                kind = next((w for w in sorted(kinds, key=len, reverse=True) if dev.endswith(w)), "")
                if kind and not any(w in other for w in kinds):
                    other = f"{other} {kind}"
                return prev.replace(dev, other, 1)
            if not any(w in t.lower() for w in kinds) and re.search(r"(켜|꺼|끄|밝게|어둡게|밝기|\d\s*도|올려|내려|낮춰|높여|열어|닫아|잠가)", t):
                t2 = re.sub(r"^(그거|그것|그것도|그|이거)\s*", "", t)
                t2 = re.sub(r"^다시\s+", "", t2)
                if not re.match(r"^((좀|다시|더|조금|많이|살짝|도로)\s*|밝기\s*\d{1,3}\S*\s*|\d{1,2}(\.\d)?\s*도\S*\s*)*(켜|꺼|끄|밝게|어둡게|밝기|올려|내려|낮춰|높여|열어|닫아|잠가|$)", t2):
                    return None   # '문 잠가 둬'처럼 다른 것을 말하면 앞 기기에 붙이지 않음 (전에는 에어컨을 껐음)
                if re.fullmatch(r"\d{1,2}(\.\d)?\s*도(로)?", t2):
                    t2 = re.sub(r"도(로)?$", "도로 맞춰줘", t2)
                m2 = re.fullmatch(r"밝기\s*(\d{1,3})\s*(%|퍼센트|프로)?\s*(으로|로)?", t2)
                if m2:
                    t2 = f"밝기 {m2.group(1)}%로 맞춰줘"
                return f"{dev} {t2}"
        if intent == "calendar" and args.get("op") in ("list", None):
            from datetime import timedelta as td_

            from jarvis.mind.when import parse_when

            if re.fullmatch(r"(그\s*)?다음\s*날(은|는)?|그\s*다음(은|는)?", t):
                w = parse_when(prev)
                if w.day:
                    d = w.day + td_(days=1)
                    return f"{d.month}월 {d.day}일 일정"
            m = re.fullmatch(r"(.{1,12}?)\s*(은|는|엔|에는)", t)
            if m and parse_when(m.group(1)).day:
                return f"{m.group(1)} 일정"
        if intent == "mail":
            m = re.fullmatch(r"(\d{1,2})\s*번\s*(은|는|도)?(\s*읽어\S*)?", t)
            if m:
                return f"{m.group(1)}번 메일 읽어줘"
        if intent == "timer" and args.get("op") == "add" and args.get("seconds"):
            secs = int(args["seconds"])
            if re.fullmatch(r"(하나|한\s*개)\s*더(\s*맞춰\S*)?", t):
                return f"{secs // 60}분 타이머" if secs % 60 == 0 else f"{secs}초 타이머"
            m = re.fullmatch(r"(\d{1,3})\s*(분|초|시간)\s*(으로|로)\s*(바꿔|변경|해)\S*", t)
            if m:
                rows = self.memory.pending_reminders()
                if rows:
                    self.memory.cancel_reminder(max(rows, key=lambda r: r[0])[0])   # 방금 맞춘 것을 끄고 새로
                return f"{m.group(1)}{m.group(2)} 타이머"
        if intent == "todo" and args.get("op") == "add" and re.fullmatch(r"(그것도|그거|그것|그것두)\s*(끝|다\s*했어|했어|끝냈어|완료)", t):
            rows = self.memory.todos()
            if rows:
                return f"{max(rows, key=lambda r: r[0])[1]} 다 했어"
        if intent == "act" and args.get("op") in ("open_app", "open_url"):
            m = re.match(r"^(거기서|거기에서|거기에|여기서|여기에|그\s*창에서|그\s*창에)\s+(.+)$", t)
            if m and args.get("op") == "open_app" and re.fullmatch(r"(메모장|노트패드|notepad|워드패드|워드|한글|엑셀)", str(args.get("target", "")), re.I) \
                    and re.search(r"(써|쓰|입력|적어)\S*$", m.group(2)):
                t = m.group(2)   # '거기에 안녕 써': 앞의 '거기에'는 쓸 글이 아님
            elif m:
                return m.group(2)   # '크롬 열어' 다음 '거기서 네이버 열어' -> '네이버 열어'
        if intent == "act" and args.get("op") == "open_app" and args.get("target"):
            app = str(args["target"])
            if re.fullmatch(r"(그거\s*|이거\s*)?(닫아|꺼|끄)\S*", t):
                return f"{app} 닫아줘"
            m = re.fullmatch(r"['\"“]?(.+?)['\"”]?\s*(이?라고\s*)?(써|쓰|입력|적어)\S*", t)
            if m and re.fullmatch(r"(메모장|노트패드|notepad|워드패드|워드|한글|엑셀)", app, re.I):
                return f"{app}에 {m.group(1).strip()} 적어줘"
        return None

    def _handle_one(self, text: str) -> str:
        self.said_before, self.said_now = self.said_now, (text.strip(), time.time())
        self.last_input_time = time.time()
        self.wm.push("user", text, 0.7)
        if self.pending_remember is not None:
            said, t0 = self.pending_remember
            self.pending_remember = None
            if time.time() - t0 < 300:
                if _YES.match(text.strip()):
                    fact = f"[정결 님이 직접 말함] {said}"
                    self.memory.add("user", text, meta={"intent": "remember_yes"})
                    self.memory.add("fact", fact, meta={"fact": fact, "remember": True}, importance=1.0)
                    self.memory.remember_fact(fact)
                    self.last_remembered = (fact, time.time())
                    return f"기억할게요: {said}"
                if _NO.match(text.strip()):
                    self.memory.add("user", text, meta={"intent": "remember_no"})
                    return "알겠어요, 기억하지 않을게요."
        if self.last_chat and time.time() - self.last_chat[2] < 600 and is_correction(text):
            out = self._correct(text)
            if out is not None:
                return out
        u = self.understand(text)
        self.memory.add("user", text, meta={"intent": u.get("intent"), "topic": u.get("topic")})

        if u["intent"] == "feedback":
            return self._feedback(float(u.get("feedback", 0)), text)

        goal = u.get("goal") or text
        self.wm.push("goal", goal, 0.8)
        context = f"{goal} | {u.get('topic', '')}"

        action, predicted = self.choose(u, context)
        detail = self._detail(action, u)
        gate_action = "run_macro" if action.startswith("run_skill:macro_") else action  # 매크로는 마우스·키보드를 씀
        if action in ("mail", "calendar", "home", "system", "obs"):
            gate_action = action + "_prepare"  # 보내기·지우기·켜고 끄기는 실행할 때 따로 묻는다
        if not self.gate.allow(gate_action, detail):
            out = Outcome(False, "알겠어요, 그 일은 하지 않을게요." if not self.gate.stopped else "마우스를 움직이셔서 멈췄어요. 이어서 하려면 '/계속'이라고 해 주세요.")
        else:
            out = self.execute(action, u, text)

        actual = 1.0 if out.ok else 0.0
        sig = self.reward.evaluate(predicted, actual, self.memory.similar_count(context))
        self.reward.note_topic(u.get("topic", ""), sig.error)
        private = bool(out.data.get("private"))   # 복사 기록처럼 보여 주기만 하고 어디에도 남기지 않는 답
        self.last_private = private
        shown = "(복사 기록을 보여 줌, 내용은 남기지 않음)" if private else out.text
        self.last_action_episode = self.memory.add(
            "action", context, action, predicted, actual, sig.error, sig.importance,
            meta={"text": text, "result": shown[:500], "goal": goal, **{k: v for k, v in out.data.items() if k == "code"}},
        )
        self.memory.add("assistant", shown)
        if self.data_dir is not None and not private and not (action == "mail" and self._mail_private()):
            from jarvis.mind.corpus import append

            append(self.data_dir, "chat", {"user": text, "reply": out.text, "action": action, "ok": out.ok})
        if not out.ok and action == "chat" and self.learner is not None:
            self.learner.want(u.get("topic") or goal)  # 답하지 못한 건 나중에 찾아서 배운다
        self.last_chat = (text, out.text, time.time()) if action == "chat" and out.ok and not private else None
        if action != "repeat":
            self.last_reply = (out.text, private)
        self.last_action_name = action   # '방금 한 거 되돌려줘'가 바로 앞 일이 집 기기였는지 볼 때
        if (out.ok or action not in ("notyet", "secret", "refuse")) and (action not in ("chat", "repeat", "feedback", "recall", "help", "routine") or (action == "routine" and (u.get("args") or {}).get("op") == "run")) \
                and not getattr(self, "_in_steps", False):   # 루틴 실행·안 된 일도 '다시 해'의 대상 (전에는 그 앞의 다른 명령을 다시 했음)
            self.last_steps = None
            self.last_ctx = (action, dict(u.get("args") or {}), text, time.time())   # '안방도', '모레는?' 같은 이어 말하기
        if action == "chat" and not private and is_self_statement(text) \
                and not any(text.strip() in f for f in self.memory.facts(text, k=5)):
            self.pending_remember = (text.strip(), time.time())
            head = out.text if out.ok else "알겠어요."   # 언어 부품이 꺼져 있어도 '나 커피 좋아해'는 기억할지 물어봄
            return head + "\n\n이 얘기 기억해 둘까요? ('응' 하시면 기억하고, '아니' 하시면 안 해요)"
        return out.text

    def _correct(self, note: str) -> str | None:
        """'아니, 그게 아니라 ~' : 바로 앞 대화 대답을 고쳐 주신 것. 고친 내용을 받아 처음 질문에 다시 대답하고,
        (처음 질문 -> 고친 대답)을 배움 재료(fix)로 남긴다. 틀린 대답은 학습에서 빠진다 (selflm/data.py)."""
        q, wrong, _ = self.last_chat
        lang = self._part(Kind.LANGUAGE)
        if lang is None:
            return None
        self._feedback(-1)   # 앞 대답은 틀린 걸로
        ctx = (self._context_for_chat(q) + "\n\n[처음 질문]\n" + q + "\n[자비스가 한 대답(틀렸다고 하심)]\n" + wrong
               + "\n[정결 님이 고쳐 주신 말]\n" + note)
        try:
            right = str(lang.call(mode="chat", text=q, context=ctx + "\n\n고쳐 주신 말을 받아들여 처음 질문에 다시 대답해. "
                                  "틀렸던 점을 한 문장으로 인정하고, 고쳐 주신 말에 없는 사실은 지어내지 마."))
        except Exception as e:
            log.info("고쳐 대답하기 실패: %s", e)
            return None
        self.memory.add("user", note, meta={"intent": "correction"})
        self.memory.add("assistant", right)
        self.memory.add("fix", f"{q} -> {right}", meta={"question": q, "wrong": wrong[:500], "note": note}, importance=0.9)
        if self.data_dir is not None:
            from jarvis.mind.corpus import append

            append(self.data_dir, "fix", {"user": q, "wrong": wrong, "note": note, "right": right})
        self.last_chat = (q, right, time.time())
        return right

    def choose(self, u: dict, context: str) -> tuple[str, float]:
        intent = u.get("intent", "chat")
        cands: list[tuple[float, str, float]] = []
        p = self.knowledge.predict(context, intent)
        cands.append((p + 0.3, intent, p))  # 이해한 의도에 가산점
        if intent in ("chat", "run_code", "write_code"):
            for score, meta in self.skills.match(u.get("goal", ""), k=2):
                if score >= 0.15:
                    a = f"run_skill:{meta.name}"
                    ps = self.knowledge.predict(context, a)
                    # 빠른 길: 목표와 맞고 잘 써 온 기술은 기본 행동보다 앞선다
                    cands.append((ps + 0.3 + score, a, ps))
        best = max(cands, key=lambda c: c[0])
        return best[1], best[2]

    def _detail(self, action: str, u: dict) -> str:
        a = u.get("args", {})
        if action == "run_code":
            return "격리 폴더에서 코드를 실행할게요:\n" + str(a.get("code", ""))[:400]
        if action.startswith("run_skill:"):
            return f"기술 '{action.split(':', 1)[1]}'을(를) 실행할게요."
        if action == "act":
            return f"화면 조작: {a}"
        if action == "computer_task":
            return f"화면을 보면서 직접 해 볼게요: {u.get('goal', '')}"
        if action == "write_code":
            return f"격리 폴더에서 코드를 쓰고 실행할게요: {u.get('goal', '')}"
        if action == "browse":
            return f"자비스 브라우저로 직접 해 볼게요: {u.get('goal', '')}"
        if action == "code_project":
            return f"프로젝트 폴더를 보고 고칠 내용을 만들게요 (고치기 전에 물어봐요): {a.get('folder', '')}"
        if action == "schedule":
            return f"반복 예약: {a.get('every', '')} {a.get('text', '')}"
        return f"{action}: {u.get('goal', '')}"

    # --- 실행 ------------------------------------------------------------
    def execute(self, action: str, u: dict, text: str) -> Outcome:
        a = u.get("args", {}) or {}
        try:
            if action.startswith("run_skill:"):
                name = action.split(":", 1)[1]
                kw = a.get("skill_args", {})
                r = self.skills.run(name, **kw)
                if r.ok:
                    return Outcome(True, str(r.output))
                fixed = self._repair_skill(name, r.error, kw)
                if fixed is not None:
                    return fixed
                return Outcome(False, f"기술 실행 실패: {r.error}")
            fn = getattr(self, f"_do_{action}", None)
            if fn is None:
                return Outcome(False, f"아직 '{action}'은(는) 할 줄 몰라요.")
            g = str(u.get("goal") or "")
            if "말고" in text and g and "말고" not in g and g in text:
                text = g   # '치과 말고 팀 회의 취소해': 원래 말 대신 '팀 회의 취소해'로 (전에는 원래 말에서 두 일정을 다 골랐음)
            if action in ("notyet", "chat", "system") and (action != "system" or a.get("op") in ("wifi", "notyet", "wifi_name")):
                fa = self._fact_answer(text, strict=True)   # '와이파이 이름 뭐였지': 기억해 둔 게 있으면 그걸로 (전에는 '와이파이 보기는 못 해요')
                if fa:
                    return Outcome(True, fa)
            return fn(a, u, text)
        except OverBudget as e:
            return Outcome(False, f"자원 한도 때문에 못 했어요: {e}")
        except PartUnavailable as e:
            return Outcome(False, str(e))
        except Exception as e:
            log.exception("실행 실패")
            return Outcome(False, f"하다가 문제가 생겼어요: {e}")

    def _context_for_chat(self, text: str) -> str:
        from jarvis.mind import style

        facts = self.memory.facts(text, k=5)
        how = style.prompt_line(style.load(self.data_dir))
        recall = [e for e in self.memory.search(text, k=5) if e.kind in ("fact", "user", "action")]
        lines = ["[알고 있는 사실]", *facts, "[비슷한 기억]"]
        lines += [f"- {e.meta.get('fact') or e.meta.get('text') or e.context} -> {e.meta.get('result', '')[:120]}" for e in recall]
        lines += ["[지금 붙잡고 있는 것]", self.wm.as_text()]
        if how:   # 정결 님이 정한 말투 (맨 앞에 둠)
            lines = ["[말투] " + how] + lines
        return "\n".join(lines)

    def handle_with_files(self, text: str, paths: list[str]) -> str:
        """채팅 창에 끌어다 놓은 파일과 함께 온 말. 파일을 읽고 그 내용을 재료로 대답한다."""
        from jarvis.mind.files import display_name, read_attachment, to_png
        from jarvis.parts.screen import OllamaVision

        self.last_input_time = time.time()
        text = text.strip() or "이 파일을 보고 무엇인지 짧게 알려줘."
        blocks, notes = [], []
        for path in paths:
            try:
                info = read_attachment(path)
            except Exception as e:
                notes.append(f"{path}: 못 읽음 ({e})")
                continue
            if info["kind"] == "text":
                blocks.append(f"[파일 {info['name']}]\n{info['text']}")
                if self.data_dir is not None:
                    from jarvis.mind.corpus import append

                    append(self.data_dir, "file", {"name": info["name"], "text": info["text"]})
            elif info["kind"] == "image":
                vision = self.reg.find(OllamaVision)
                if vision is not None and vision.available():
                    try:
                        desc = self.reg.use(vision).call(png=to_png(_Path(path)), question=f"사용자의 말: \"{text}\". 이 그림을 보고 한국어로 답해라.")
                        blocks.append(f"[그림 {info['name']}에 대한 화면 이해 모델의 답]\n{desc}")
                    except Exception as e:
                        notes.append(f"{info['name']}: 그림을 못 봤어요 ({e})")
                else:
                    notes.append(f"{info['name']}: 그림을 보려면 화면 이해 모델(qwen3-vl:2b)이 필요해요")
            else:
                notes.append(f"{info['name']}: 이 종류의 파일은 아직 못 읽어요 ({info['size']:,}바이트)")
        self.memory.add("user", f"{text} (파일: {', '.join(display_name(p) for p in paths)})")
        lang = self._part(Kind.LANGUAGE)
        if not blocks:
            reply = "\n".join(notes) or "파일을 읽지 못했어요."
        elif lang is None:
            reply = "언어 부품이 꺼져 있어서 파일 내용만 보여 드려요.\n" + "\n\n".join(b[:1500] for b in blocks)
        else:
            kw = {"stream": self.stream_cb} if self.stream_cb is not None else {}
            ctx = self._context_for_chat(text) + "\n\n[정결 님이 보낸 파일]\n" + "\n\n".join(blocks)[:24000]
            reply = str(lang.call(mode="chat", text=text, context=ctx, **kw))
            if notes:
                reply += "\n\n" + "\n".join(notes)
        self.memory.add("assistant", reply)
        return reply

    def _screen_answer(self, text: str) -> Outcome | None:
        """'이거 뭐야', '지금 화면에 뭐 있어' 처럼 화면을 가리키는 말이면 지금 화면을 보고 답한다 (스카이다이브처럼).

        화면 이해 모델(Qwen3-VL)이 있으면 화면 사진과 질문을 같이 주고, 없으면 창 구조·글자를 읽어서 대화 재료로 넣는다.
        """
        from jarvis.parts.screen import OllamaVision, ScreenWatcher

        watcher, vision = self.reg.find(ScreenWatcher), self.reg.find(OllamaVision)
        if watcher is not None and vision is not None and watcher.available() and vision.available():
            try:
                png = self.reg.use(watcher).call(force=True)
                ans = self.reg.use(vision).call(png=png, question=f"사용자가 지금 이 화면을 보며 묻는다: \"{text}\". 화면을 보고 한국어로 짧게 답해라.")
                if ans:
                    return Outcome(True, str(ans))
            except Exception as e:
                log.info("화면 보고 답하기 실패: %s", e)
        try:
            view, _ = self.agent.observe()
        except Exception:
            return None
        if view.startswith("(") or not view.strip():
            return None
        lang = self._part(Kind.LANGUAGE)
        if lang is None:
            return Outcome(True, "지금 화면:\n" + view[:1500])
        ctx = self._context_for_chat(text) + "\n[지금 화면]\n" + view[:3000]
        return Outcome(True, str(lang.call(mode="chat", text=text, context=ctx)))

    _FACT_Q = re.compile(r"(뭐|뭘|뭐였|뭐더라|뭐지|뭐야|언제|어디|몇|누구|알려|말해|였지|더라|\?)")
    _FACT_STOP = {"내", "제", "나", "너", "뭐야", "뭐지", "뭐였지", "뭐더라", "언제야", "어디야", "알려줘", "있어", "우리", "이야", "뭐", "좀", "정결",
                  "내가", "제가", "거", "건", "게", "그거", "말해줘", "알려", "줘", "였지", "더라", "언제였지", "몇이야", "누구야", "어디였지"}

    def _fact_answer(self, text: str, strict: bool = False) -> str | None:
        """기억해 둔 말에서 답 찾기. 띄어쓰기를 무시하고 ('차번호' = '차 번호'), 물은 낱말을 가장 많이 담은 기억만 ('엄마 번호'에 차 번호까지 늘어놓지 않게).
        strict: 물은 낱말이 모두 들어간 기억만 (다른 일로 갈 말을 가로채지 않게)."""
        q = text.strip().rstrip("?.! ")
        if not self._FACT_Q.search(text):
            return None
        words = [w for w in re.findall(r"[가-힣A-Za-z0-9]{1,}", q) if w not in self._FACT_STOP]
        stems = []
        for w in words:
            w2 = re.sub(r"(은|는|이|가|을|를|도|의|야|이야|였지|더라)$", "", w) if len(w) >= 3 else w
            if len(w2) >= 2 and not self._FACT_Q.fullmatch(w2):
                stems.append(w2)
        for w in words:   # '싫어하는 음식' -> '싫어' ('나 오이 싫어해'를 찾게)
            m_ = re.match(r"^(.{2,}?)(하는|하던|했던|한|해|하는데)$", w)
            if m_ and re.search(r"(싫어|좋아|무서워|못해|잘해|귀찮아|미워)$", m_.group(1)):
                stems.append(m_.group(1))
        if re.search(r"(연락처|폰\s*번호|핸드폰|휴대폰)", q):   # '엄마 연락처 뭐였지' -> 전화번호 기억
            stems += ["번호", "전화"]
        for x, y in zip(words, words[1:]):   # '못 먹는' -> '못먹'
            j = re.sub(r"(는|은|던|을|를|어|아|지|거|게)$", "", x + y)
            if len(x) == 1 and len(j) >= 2:
                stems.append(j)
        if re.search(r"(댔|대놨|대\s*놨|세웠|세워\s*뒀|주차했)", q):
            stems.append("주차")   # '차 어디 댔지' -> '회사 주차는 B2'
        stems = list(dict.fromkeys(stems))
        if not stems:
            return None
        rows = [txt for _i, _t, txt in self.memory.fact_rows(None, 200)]
        scored = []
        for f in rows:
            fc = f.replace(" ", "")
            s = sum(1 for w in stems if w.replace(" ", "") in fc)
            if s:
                scored.append((s, f))
        if not scored:
            return None
        if re.search(r"(^|\s)(내|제|나의|저의|내가|제가)\s", q + " "):   # '내 생일 언제야': 엄마 생일은 빼고 (전에는 둘 다 말했음)
            other = re.compile(r"^(우리\s*)?(엄마|아빠|어머니|아버지|형|누나|오빠|언니|동생|여친|여자\s*친구|남친|남자\s*친구|아내|남편|와이프|친구|팀장|할머니|할아버지|이모|삼촌|고모|딸|아들|\S+\s*씨|\S+\s*님)\S*\s")
            mine = [(s, f) for s, f in scored if not other.match(re.sub(r"^\[[^\]]{1,20}\]\s*", "", f))]
            if not mine:
                return None   # '내 이름 뭐야'에 팀장님 이름을 말하지 않게
            scored = mine
        best = max(s for s, _ in scored)
        need = len([w for w in stems if not any(w in o and w != o for o in stems)])   # '못먹'이 있으면 '먹는'은 덜 중요
        if strict and best < max(1, min(need, len(stems))):
            return None
        top = [f for s, f in scored if s == best][:3]
        return "기억하는 것: " + " / ".join(top)

    def _do_chat(self, a, u, text) -> Outcome:
        if _SCREEN_WORDS.search(text):
            out = self._screen_answer(text)
            if out is not None:
                return out
        mf = re.match(r"^((?:우리\s*)?(?:내|제|나의|저의|엄마|아빠|형|누나|오빠|언니|동생|아내|남편|와이프)\s+\S+(?:\s*번호|\s*이름|\s*주소)?)\s*(?:은|는|을|를|이|가)?\s+(.+?)\s*(?:으로|로)\s*(?:바꿔|고쳐|수정해|바뀌었어|바뀌었|바꿨어|바뀜)\S*\s*\.?$", text.strip())
        if mf and self.memory.fact_rows(mf.group(1), 10):
            return self._do_memory_fix({"query": mf.group(1), "text": mf.group(2)}, u, text)
        mc = re.match(r"^아니(?:야|요|지)?\s*[,.]?\s*((?:우리\s*)?(?:내|제|나의|저의|엄마|아빠|형|누나|오빠|언니|동생|아내|남편|와이프)\s+\S+(?:\s*번호|\s*이름|\s*주소)?)\s*(?:은|는|이|가)?\s+(.+?)\s*(?:이야|야|이에요|예요|에요|이거든|거든|이라고|라고)\s*[.!]?$", text.strip())
        if mc and not re.search(r"(아니|몰라|모르|\?|뭐|언제|어디|누구|몇)", mc.group(2)) and self.memory.fact_rows(mc.group(1), 10):
            return self._do_memory_fix({"query": mc.group(1), "text": mc.group(2)}, u, text)   # '아니 내 생일 4월 5일이야': 기억 고치기 (예전 기억은 남김)
        if re.fullmatch(r"((내|제)\s*이름\s*(이|은)?\s*(뭐|뭘까|뭐야|뭐지|뭐였지|뭐더라|알아|기억해)\S*|나\s*누구(야|게|지|게요|예요)?|내가\s*누구(야|게|지)?|내가\s*누군지\s*알아)\s*\??", text.strip().rstrip(".!")) \
                and not self.memory.fact_rows("이름", 5):
            me = getattr(self, "my_name", "") or ""
            return Outcome(True, f"{me} 님이에요 (설정에 적힌 이름이에요. 바꾸려면 jarvis.toml 의 [connect] my_name 을 고쳐 주세요)." if me
                           else "아직 이름을 몰라요. '내 이름은 ~야 기억해'라고 알려 주세요.")
        lang = self._part(Kind.LANGUAGE)
        if lang is None:
            small = _small_talk(text)
            if small:
                return Outcome(True, small)
            fa = self._fact_answer(text)
            if fa:
                return Outcome(True, fa)
            qm = re.match(r"^(내|제|나의|저의|우리\s*\S+)\s+(.{1,12}?)\s*(은|는|이|가)?\s*(언제|뭐|어디|몇\s*\S*|누구)(야|예요|에요|였지|더라|지)?\s*\??$", text.strip())
            if qm:   # '내 생일 언제야': 기억에 없으면 그렇다고 말하고 알려 주는 법을 안내
                what = f"{qm.group(1)} {qm.group(2)}"
                c = ord(what[-1]) - 0xAC00
                josa = "은" if 0 <= c < 11172 and c % 28 else "는"
                return Outcome(False, f"'{what}'에 대해 기억하는 게 없어요. '{what}{josa} ~야 기억해'처럼 알려 주시면 기억해 둘게요.")
            return Outcome(False, "지금은 대화용 언어 부품이 꺼져 있어요. Ollama를 켜면 대화할 수 있어요.")
        kw = {"stream": self.stream_cb} if self.stream_cb is not None else {}
        return Outcome(True, str(lang.call(mode="chat", text=text, context=self._context_for_chat(text), **kw)))

    def _do_remember(self, a, u, text) -> Outcome:
        import re as re_

        fact = (a.get("fact") if a.get("fact") is not None and "fact" in a else (u.get("goal") or text)).strip()
        if not fact and re_.fullmatch(r"\s*(그럼\s*|자\s*)?기억\s*(해|해\s*줘|해\s*둬|해\s*놔|해\s*줄래|해\s*주세요|해줘|해둬|해놔)\s*[.!]?\s*", text):
            return Outcome(False, "무엇을 기억할지 말씀해 주세요 (예: '기억해 줘, 내 신발 사이즈는 270').")
        if not fact:
            fact = (u.get("goal") or text).strip()
        if re_.fullmatch(r"(방금|아까|조금\s*전에?|좀\s*전에?|앞에서|지금)?\s*(내가|제가)?\s*(말한|한\s*말|얘기한|이야기한|한)\s*(거|것|말|얘기|내용)?|그거|그\s*말|그\s*얘기", fact):
            prev = self.said_before
            if prev is None or time.time() - prev[1] > 600 or not prev[0] or re_.search(r"기억", prev[0]):
                return Outcome(False, "바로 앞에 하신 말을 못 찾았어요. 기억할 내용을 직접 말씀해 주세요 (예: '기억해줘: 난 매운 거 못 먹어').")
            fact = prev[0]
        if not fact:
            return Outcome(False, "무엇을 기억할지 말씀해 주세요.")
        lab = re_.fullmatch(r"\s*(.{0,12}?)\s*(의\s*)?(전화\s*번호|폰\s*번호|휴대폰\s*번호|주소|생일|이메일|메일\s*주소|신발\s*사이즈|사이즈|혈액형|기념일)\s*(은|는|이|가|을|를)?\s*", fact)
        if lab:   # '엄마 전화번호 기억해': 번호가 없어 이름만 기억하게 됨 (전에는 '엄마 전화번호'만 기억했다고 함)
            what_ = f"{lab.group(1).strip()} {lab.group(3)}".strip()
            return Outcome(False, f"{what_}이(가) 뭔지 같이 말씀해 주세요. 예: '{what_}는 ... 이야, 기억해 줘'. 지금은 기억하지 않았어요.")
        self.memory.add("fact", fact, meta={"fact": fact, "remember": True}, importance=1.0)
        self.memory.remember_fact(fact)  # 직접 기억하라고 한 건 바로 장기 기억에 (잘 때까지 안 기다림)
        self.wm.push("fact", fact, 0.6)
        self.last_remembered = (fact, time.time())
        return Outcome(True, f"기억할게요: {fact}")

    def _do_forget(self, a, u, text) -> Outcome:
        """잊기: 어떤 기억인지 보여 주고 먼저 물은 뒤 숨김 (지우지 않음, '잊은 기억 보여줘'로 되돌릴 수 있음)."""
        import re as re_

        what = (a.get("what") or "").strip()
        m = re_.match(r"^(\d+)\s*번\s*(기억)?\s*(은|는|을|를)?\s*$", what)
        if m:
            n = int(m.group(1))
            if not (1 <= n <= len(self.last_fact_list)):
                return Outcome(False, "몇 번 기억인지 모르겠어요. 먼저 '나에 대해 뭐 기억해?'라고 해 주세요.")
            rows = [self.last_fact_list[n - 1]]
        else:
            what = re_.sub(r"\s*(관련|에\s*대한)?\s*(기억|거|것)?\s*(은|는|을|를|좀|다)?\s*$", "", what).strip()
            lr = getattr(self, "last_remembered", None)
            if not what and lr and time.time() - lr[1] < 600:   # '그거 잊어줘': 방금 기억한 것
                rows = [(i, txt) for i, _t, txt in self.memory.fact_rows(lr[0][-30:], 20) if txt == lr[0]][:1]
                if not rows:
                    return Outcome(False, "방금 기억한 걸 찾지 못했어요. 무엇을 잊을지 말씀해 주세요.")
            elif not what:
                return Outcome(False, "무엇을 잊을지 말씀해 주세요.")
            else:
                rows = [(i, txt) for i, _t, txt in self.memory.fact_rows(what, 20)]
            if not rows and what:
                return Outcome(False, f"'{what}' 이(가) 들어간 기억이 없어요.")
        shown = "\n".join(f"- {txt[:100]}" for _i, txt in rows)
        if not self.gate.allow("forget_fact", f"이 기억 {len(rows)}개를 잊을까요? (지우지 않고 숨겨 둬요)\n{shown}"):
            return Outcome(False, "알겠어요, 잊지 않았어요.")
        now = time.time()   # 한 번에 잊은 것은 같은 때로 (목록 순서가 보여 준 순서와 같게)
        n = sum(self.memory.hide_fact(i, now) for i, _ in rows)
        self.last_fact_list = []
        return Outcome(True, f"기억 {n}개를 잊었어요. 지우지 않고 숨겨 뒀어요 ('잊은 기억 보여줘'로 보고 되살릴 수 있어요).")

    last_reply = None   # (바로 앞 대답, 남기면 안 되는 대답인지)

    brightness_lib = None   # 시험용 (screen_brightness_control 대신)

    def _screen_brightness(self, a) -> Outcome:
        """'화면 밝기 낮춰줘', '모니터 밝기 50%로': screen_brightness_control (노트북 화면은 WMI, 모니터는 DDC/CI)."""
        sbc = self.brightness_lib
        if sbc is None:
            try:
                import screen_brightness_control as sbc
            except ImportError:
                return Outcome(False, "화면 밝기를 바꾸려면 screen-brightness-control 이 필요해요 (pip install screen-brightness-control).")
        try:
            cur = [int(x) for x in sbc.get_brightness()]
        except Exception as e:
            return Outcome(False, f"화면 밝기를 못 읽었어요 ({e}). 모니터는 모니터 메뉴에서 DDC/CI 가 켜져 있어야 해요.")
        if not cur:
            return Outcome(False, "밝기를 바꿀 수 있는 화면을 못 찾았어요. 모니터는 모니터 메뉴에서 DDC/CI 가 켜져 있어야 해요.")
        if a.get("value") is None and a.get("step") is None:
            return Outcome(True, "화면 밝기: " + ", ".join(f"{v}%" for v in cur))
        if a.get("value") is not None:
            new = [int(a["value"])] * len(cur)
        else:
            new = [max(0, min(100, v + int(a["step"]))) for v in cur]
        if not self.gate.allow("system_brightness", "화면 밝기 " + ", ".join(f"{o}%→{n}%" for o, n in zip(cur, new))):
            return Outcome(False, "알겠어요, 밝기는 그대로 둘게요.")
        try:
            for i, v in enumerate(new):
                sbc.set_brightness(v, display=i)
        except Exception as e:
            return Outcome(False, f"화면 밝기를 못 바꿨어요 ({e}). 모니터는 모니터 메뉴에서 DDC/CI 가 켜져 있어야 해요.")
        return Outcome(True, "화면 밝기를 바꿨어요: " + ", ".join(f"{o}% → {n}%" for o, n in zip(cur, new)))

    _HELP_TOPIC = {
        "메일": ["'안 읽은 메일 보여줘'", "'김팀장 메일 읽어줘'", "'abc@naver.com 으로 \"자료 보냈습니다\" 보내줘' (보내기 전에 물어봐요)", "'김팀장한테 알겠다고 답장해줘'"],
        "일정": ["'오늘 일정 뭐야'", "'내일 오후 3시에 치과 일정 추가'", "'팀 회의 4시로 옮겨줘' (먼저 물어봐요)", "'앞으로 일주일 일정'"],
        "알람": ["'10분 타이머'", "'내일 아침 7시에 깨워줘'", "'30분 뒤에 빨래 꺼내라고 알려줘'", "'알림 뭐 있어'"],
        "예약": ["'매일 아침 8시에 날씨 알려줘'", "'예약된 거 뭐 있어'", "'날씨 예약 취소'"],
        "루틴": ["'굿나잇이라고 하면 거실 불 끄고 내일 날씨 알려줘'", "'루틴 뭐 있어'", "'퇴근 루틴 실행'"],
        "기억": ["'내 생일은 3월 5일이야 기억해'", "'내 생일 언제야'", "'뭐 기억하고 있어'", "'내 생일 4월 2일로 바꿔줘'"],
        "디스코드": ["'디스코드 새 메시지 보여줘'", "'디스코드에 '오늘 방송은 9시부터' 보내줘' (보내기 전에 물어봐요)", "'디스코드에 방송 시작 알림 보내줘'"],
        "마크 서버": ["'마크 서버 상태'", "'마크 서버 접속자 누구야'", "'마크 서버에 \"점검 10분 전\" 공지 보내줘' (보내기 전에 물어봐요)", "'마크 서버에 /time set day 보내줘' (보내기 전에 물어봐요)"],
        "방송": ["'방송 준비해줘'", "'방금 거 하이라이트 표시해'", "'방송 몇 분 했어'", "'방송 제목 오늘은 마크로 바꿔줘' (먼저 물어봐요)"],
    }

    def _do_help(self, a, u, text) -> Outcome:
        from jarvis.commands import HELP

        tp = str(a.get("topic") or "")
        if tp in self._HELP_TOPIC:   # '메일 보내는 법': 그 일에 쓰는 말만
            return Outcome(True, f"{tp}{'은' if (ord(tp[-1]) - 0xAC00) % 28 else '는'} 이렇게 말씀하시면 돼요:\n" + "\n".join("- " + x for x in self._HELP_TOPIC[tp]))
        return Outcome(True, "이런 걸 할 수 있어요 (말로 하시면 돼요):\n" + HELP)

    def _do_snooze(self, a, u, text) -> Outcome:
        """'알림 미뤄줘', '방금 알림 10분 뒤에 다시 알려줘': 바로 앞에 울린 알림(1시간 안)을 그대로 다시 예약."""
        from datetime import datetime as dt_

        last = getattr(self.memory, "last_fired", None)
        if not last or time.time() - last[1] > 3600:
            return Outcome(False, "미룰 알림이 없어요 (1시간 안에 울린 알림만 미룰 수 있어요).")
        mins = int(a.get("minutes") or 10)
        if not (1 <= mins <= 24 * 60):
            return Outcome(False, "1분에서 24시간 사이로 말씀해 주세요.")
        what = last[0]
        due = time.time() + mins * 60
        self.memory.add_reminder(due, what)
        span = f"{mins // 60}시간" if mins % 60 == 0 and mins >= 60 else f"{mins}분"
        return Outcome(True, f"'{what}' 알림을 {span} 뒤({dt_.fromtimestamp(due):%H:%M})에 다시 알려 드릴게요.")

    def _do_repeat(self, a, u, text) -> Outcome:
        if not self.last_reply or not self.last_reply[0]:
            return Outcome(False, "다시 말씀드릴 앞 대답이 없어요.")
        said, private = self.last_reply
        if a.get("plain"):
            lang = self._part(Kind.LANGUAGE)
            if lang is not None and not private:
                try:
                    easy = str(lang.call(mode="chat", text="아래 대답을 쉬운 말로 두세 문장으로 다시 풀어 말해. 없는 내용은 보태지 마.\n\n" + said[:2000], context=""))
                    if easy.strip():
                        return Outcome(True, easy)
                except Exception:
                    pass
            return Outcome(True, "더 쉽게 풀어 말하려면 언어 부품(Ollama)이 켜져 있어야 해요. 앞 대답을 다시 보여 드려요:\n" + said,
                           {"private": True} if private else {})
        return Outcome(True, said, {"private": True} if private else {})

    def _do_window_list(self, a, u, text) -> Outcome:
        """'지금 앞에 있는 창 뭐야', '열린 창 뭐 있어': 창 이름만 (누르지 않음). 창 제목에 개인 내용이 있을 수 있어 배움 재료로 남기지 않음."""
        if a.get("front"):
            read = self.fg_reader
            if read is None:
                from jarvis.core.foreground import foreground as read
            fg = read() or {}
            title = str(fg.get("title", "")).strip()
            if not title:
                return Outcome(False, "앞에 있는 창을 못 읽었어요 (윈도우에서만 돼요).")
            proc = str(fg.get("process", "") or fg.get("proc", "")).strip()
            return Outcome(True, f"앞에 있는 창: '{title[:80]}'" + (f" ({proc})" if proc else ""), {"private": True})
        from jarvis.core import winlayout

        be = self.win_backend or winlayout.backend()
        if be is None:
            return Outcome(False, "열린 창 보기는 윈도우에서만 할 수 있어요.")
        wins = [(exe, title) for _, exe, title, *_ in be.list() if title.strip()]
        if not wins:
            return Outcome(True, "열린 창이 없어요.")
        lines = [f"열린 창 {len(wins)}개" + (" (앞의 15개)" if len(wins) > 15 else "")]
        lines += [f"{i}. {title[:60]} ({exe})" for i, (exe, title) in enumerate(wins[:15], 1)]
        lines.append("'크롬 창 앞으로 가져와줘'처럼 말하면 그 창으로 바꿔요.")
        return Outcome(True, "\n".join(lines), {"private": True})

    def _do_last_commands(self, a, u, text) -> Outcome:
        """'방금 뭐 시켰지': 정결 님이 마지막으로 하신 말 (이번 말은 빼고) 그대로."""
        from datetime import datetime as dt_

        n = int(a.get("n") or 3)
        eps = [e for e in self.memory.recent(n + 5, kind="user") if e.context.strip() != text.strip()]
        eps = sorted(eps, key=lambda e: e.id)[-n:]
        if not eps:
            return Outcome(True, "아직 시키신 말이 없어요.")
        lines = [f"마지막으로 하신 말 {len(eps)}개 (오래된 것부터):"]
        lines += [f"- {dt_.fromtimestamp(e.t):%m-%d %H:%M} {e.context[:100]}" for e in eps]
        return Outcome(True, "\n".join(lines))

    def _do_learned(self, a, u, text) -> Outcome:
        """'뭐 배웠어', '내가 고쳐준 거 뭐야': 남겨 둔 것을 그대로 (지어내지 않음)."""
        from datetime import datetime as dt_

        out = []
        rows = self.memory.fact_rows(limit=5)
        if rows:
            out.append("최근 기억한 것:")
            out += [f"- {dt_.fromtimestamp(t):%m-%d} {txt[:80]}" for _, t, txt in rows]
        fixed = self.memory.fixed_facts(limit=3)
        if fixed:
            out.append("정결 님이 고쳐 준 기억:")
            out += [f"- '{old[:40]}' → '{new[:40]}'" for old, new, _ in fixed]
        n_fix, last_fix = 0, []
        if self.data_dir is not None:
            from jarvis.mind.corpus import read

            for r in read(self.data_dir, "fix"):
                n_fix += 1
                last_fix = (last_fix + [r])[-3:]
        if n_fix:
            out.append(f"고쳐 주신 대답 {n_fix}개 (다음 학습 때 더 무겁게 배워요). 최근 것:")
            out += [f"- '{str(r.get('user', ''))[:40]}' → 고쳐 주신 말 '{str(r.get('note', ''))[:40]}'" for r in reversed(last_fix)]
        pend = list(getattr(self.learner, "pending", []) or [])
        if pend:
            out.append("답을 못 해서 배우려고 적어 둔 주제: " + ", ".join(pend[:5]))
        if not out:
            return Outcome(True, "아직 기억하거나 배운 게 없어요. '기억해줘: ~'라고 하시거나 틀린 대답을 고쳐 주시면 남겨 둬요.")
        return Outcome(True, "\n".join(out))

    def _do_clock(self, a, u, text) -> Outcome:
        """'지금 몇 시야', '오늘 무슨 요일이야': PC 시계 그대로 (언어 부품 없이)."""
        from datetime import datetime as dt_

        now = dt_.now()
        wd = "월화수목금토일"[now.weekday()]
        ampm = "오전" if now.hour < 12 else "오후"
        h12 = now.hour % 12 or 12
        return Outcome(True, f"지금은 {now.year}년 {now.month}월 {now.day}일 {wd}요일, {ampm} {h12}시 {now.minute}분이에요 (PC 시계).")

    def _do_memory_replace(self, a, u, text) -> Outcome:
        """'내 차는 소나타야' (전에 '내 차는 아반떼'): 바꿀지 먼저 묻고, 예전 기억은 '고친 기억'으로 남김."""
        if a.get("same"):
            return Outcome(True, f"이미 그렇게 기억하고 있어요: {a.get('old')}")
        old, new = str(a.get("old", "")), str(a.get("new", ""))
        if not self.gate.allow("fact_replace", f"전에는 '{old}'라고 기억했어요. '{new}'로 바꿀까요?"):
            return Outcome(False, f"알겠어요, 그대로 '{old}'로 기억할게요.")
        if not self.memory.fix_fact(int(a.get("id", 0)), new):
            return Outcome(False, "그 기억을 못 찾아서 바꾸지 못했어요.")
        return Outcome(True, f"바꿨어요: '{old}' → '{new}' (예전 기억은 '고친 기억'으로 남겨 뒀어요).")

    def _do_remember_offer(self, a, u, text) -> Outcome:
        """같은 주제 기억이 없는 자기 얘기: 기억할지 물음 (응/아니)."""
        said = str(a.get("text") or text).strip()
        self.pending_remember = (said, time.time())
        return Outcome(True, f"'{said}' 기억해 둘까요? ('응' 하시면 기억하고, '아니' 하시면 안 해요)")

    def _do_usage_stats(self, a, u, text) -> Outcome:
        """'요즘 나 뭐 많이 시켰어': 종류와 횟수만 (말 내용은 보여 주지 않음)."""
        from jarvis.mind.usage import report

        return Outcome(True, report(self.memory.db, int(a.get("days") or 7)))

    def _do_nickname(self, a, u, text) -> Outcome:
        """'앞으로 거실 불을 큰 불이라고 부를게', '별명 뭐 있어', '큰 불 별명 빼줘'. 빼도 지우지 않고 표시만."""
        from jarvis.mind import nicknames

        if self.data_dir is None:
            return Outcome(False, "별명을 남길 곳이 없어요.")
        op = a.get("op")
        if op == "list":
            names = nicknames.active(self.data_dir)
            if not names:
                return Outcome(True, "아직 배운 별명이 없어요. ('앞으로 거실 불을 큰 불이라고 부를게'처럼 말해 주세요)")
            return Outcome(True, "배운 별명:\n" + "\n".join(f"- {k} = {v}" for k, v in names.items()))
        if op == "remove":
            alias = str(a.get("alias", ""))
            got = nicknames.remove_alias(self.data_dir, alias)
            if got is None:
                return Outcome(False, f"'{alias}'이라는 별명은 없어요. ('별명 뭐 있어'로 볼 수 있어요)")
            return Outcome(True, f"'{alias}' 별명을 뺐어요 (뜻: {got}). 다시 쓰려면 '{got}을 {alias}이라고 부를게'라고 해 주세요.")
        alias, target = str(a.get("alias", "")), str(a.get("target", ""))
        before = nicknames.set_alias(self.data_dir, alias, target)
        extra = f" (전에는 {before}였어요)" if before and before != target else ""
        return Outcome(True, f"알겠어요, 앞으로 '{alias}'은(는) {target}(으)로 알아들을게요{extra}. ('별명 뭐 있어', '{alias} 별명 빼줘')")

    def _do_style(self, a, u, text) -> Outcome:
        from jarvis.mind import style

        if self.data_dir is None:
            return Outcome(False, "말투를 남길 곳이 없어요.")
        cur = style.load(self.data_dir)
        if a.get("show"):
            return Outcome(True, f"말투 설정: {style.describe(cur)}")
        if a.get("reset"):
            style.save(self.data_dir, {})
            return Outcome(True, "말투를 기본으로 돌렸어요.")
        if a.get("call"):
            new = {**cur, "call": "" if a["call"] == "-" else str(a["call"])}
            style.save(self.data_dir, new)
            return Outcome(True, "알겠어요, 원래대로 정결 님이라고 부를게요." if a["call"] == "-" else f"알겠어요, 앞으로 {a['call']}(이)라고 부를게요. ('원래대로 불러줘'로 되돌려요)")
        new = {**cur, **{k: v for k, v in a.items() if k in ("length", "speech") and v}}
        style.save(self.data_dir, new)
        d = style.describe(new)
        said = d.replace("반말", "반말로").replace("존댓말", "존댓말로") if ("반말" in d or "존댓말" in d) else d
        said = said.replace("짧게, ", "짧게 ").replace("자세히, ", "자세히 ")
        return Outcome(True, f"알겠어요, 다음 대답부터 {said} 할게요. ('말투 설정 보여줘', '말투 원래대로 해줘')")

    def _do_memory_restore(self, a, u, text) -> Outcome:
        n = int(a.get("number") or 0)
        if not (1 <= n <= len(self.last_hidden_list)):
            return Outcome(False, "몇 번 기억인지 모르겠어요. 먼저 '잊은 기억 보여줘'라고 해 주세요.")
        fid, txt = self.last_hidden_list[n - 1]
        if not self.memory.unhide_fact(fid):
            return Outcome(False, "그 기억은 이미 되살아나 있어요.")
        self.last_hidden_list = []
        return Outcome(True, f"다시 기억할게요: {txt[:100]}")

    def _do_remind(self, a, u, text) -> Outcome:
        if a.get("at_text"):   # 시각을 말한 알림. 시각 없이 날만 말하면 정해 둔 때(아침 8시 등)로 하고 그렇다고 말함
            from datetime import datetime as dt_

            from jarvis.mind.when import ko_day, parse_when

            w = parse_when(str(a["at_text"]), dt_.now())
            note = ""
            if w.has_time and w.start is not None:
                due = w.start
            elif w.day is not None:
                part = next(((k, h) for k, h in (("새벽", 6), ("아침", 8), ("오전", 9), ("점심", 12), ("낮", 13), ("오후", 15), ("저녁", 18), ("밤", 21))
                             if k in str(a["at_text"])), ("", 9))
                due = dt_.combine(w.day, dt_.min.time()).replace(hour=part[1])
                note = f" (시각을 안 말씀하셔서 {part[0] or ''}{' ' if part[0] else ''}{part[1]}시로 했어요. 바꾸려면 시각을 같이 말해 주세요)"
            else:
                return Outcome(False, "언제 알려 드릴지 모르겠어요. 예: '저녁 8시에 약 먹으라고 알려줘'")
            if due.timestamp() <= time.time():
                return Outcome(False, f"{ko_day(due)} {due:%H:%M}은 이미 지났어요. 다른 시각으로 말씀해 주세요.")
            self.memory.add_reminder(due.timestamp(), str(a.get("text") or "알림"))
            return Outcome(True, f"{ko_day(due)} {due:%H:%M}에 알려 드릴게요: {a.get('text')}{note}")
        minutes = float(a.get("minutes", 0))
        if minutes <= 0:
            return Outcome(False, "몇 분 뒤에 알려 드릴지 말씀해 주세요.")
        self.memory.add_reminder(time.time() + minutes * 60, a.get("text", "알림"))
        secs = round(minutes * 60)
        span = (f"{secs // 60}분 {secs % 60}초" if secs % 60 and secs >= 60 else f"{secs}초" if secs < 60 else
                f"{secs // 3600}시간 {secs % 3600 // 60}분" if secs >= 3600 and secs % 3600 else f"{secs // 3600}시간" if secs >= 3600 else f"{secs // 60}분")
        return Outcome(True, f"{span} 뒤에 알려 드릴게요: {a.get('text', '')}")

    def search(self, query: str, k: int = 5) -> list[dict]:
        """검색 부품을 우선순위대로 써 보고 결과가 나온 첫 부품의 결과를 돌려준다."""
        for part in [p for p in self.reg.all() if p.kind == Kind.SEARCH]:
            try:
                if not part.available():
                    continue
                res = self.reg.use(part).call(query=query, k=k)
            except Exception as e:
                log.info("검색 부품 실패 %s: %s", part.name, e)
                continue
            if res:
                return res
        return []

    _SITE_SEARCH = {"유튜브": "https://www.youtube.com/results?search_query=", "네이버": "https://search.naver.com/search.naver?query=",
                    "구글": "https://www.google.com/search?q=", "다음": "https://search.daum.net/search?q=", "빙": "https://www.bing.com/search?q=",
                    "위키백과": "https://ko.wikipedia.org/w/index.php?search="}

    def _do_search_web(self, a, u, text) -> Outcome:
        if a.get("clipboard"):   # '이거 검색해': 복사해 둔 글 (없으면 복사하라고 말함)
            from jarvis.core.clipboard import read_text

            clip = re.sub(r"\s+", " ", (self.clipboard_reader or read_text)() or "").strip()
            if not clip:
                return Outcome(False, "복사해 둔 글이 없어요. 검색할 글을 복사(Ctrl+C)한 뒤 다시 말해 주세요. 아무것도 검색하지 않았어요.")
            a = dict(a, query=clip[:100], clipboard=False)
        site = str(a.get("site") or "")
        if site in self._SITE_SEARCH and a.get("query"):   # '유튜브에서 고양이 영상 찾아줘': 그 사이트의 검색 결과 화면을 엶
            import urllib.parse

            return self._do_act({"op": "open_url", "url": self._SITE_SEARCH[site] + urllib.parse.quote(str(a["query"])),
                                 "label": f"{site}에서 '{a['query']}' 검색 결과"}, u, text)
        results = self.search(a.get("query") or u.get("goal") or text)
        if not results:
            return Outcome(False, "검색 결과가 없어요 (검색 엔진이 모두 막혔거나 결과가 없음).")
        lines = [f"{i + 1}. {r['title']} - {r['url']}\n   {r['snippet'][:150]}" for i, r in enumerate(results)]
        return Outcome(True, "\n".join(lines), {"results": results})

    def _do_read_web(self, a, u, text) -> Outcome:
        part = self._part(Kind.READ)
        if part is None:   # 전에는 'NoneType' 오류가 났음
            return Outcome(False, "웹 페이지 읽기 부품을 쓸 수 없어요. '점검.bat'으로 부품 상태를 확인해 주세요.")
        page = part.call(url=a["url"])
        task = a.get("task", "")
        lang = self._part(Kind.LANGUAGE) if task else None
        if lang is not None:
            kw = {"stream": self.stream_cb} if self.stream_cb is not None else {}
            ctx = f"[웹 페이지 {page['title']} ({a['url']})]\n{page['text'][:12000]}"
            ans = str(lang.call(mode="chat", text=task + " (페이지에 없는 내용은 쓰지 마)", context=ctx, **kw))
            return Outcome(True, f"{ans}\n\n출처: {a['url']}", page)
        return Outcome(True, f"{page['title']}\n{page['text'][:1500]}", page)

    BROWSERS = ("chrome.exe", "msedge.exe", "firefox.exe", "whale.exe", "brave.exe", "opera.exe")

    def _do_page(self, a, u, text) -> Outcome:
        """지금 보고 계신 브라우저 페이지: 주소창 주소를 복사(Ctrl+L, Ctrl+C, Esc)해서 그 페이지를 읽고 요약·번역."""
        import time as t_

        from jarvis.core.foreground import foreground

        fg = foreground() if self.foreground_reader is None else self.foreground_reader()
        if not fg or (fg.get("process") or "").lower() not in self.BROWSERS:
            return Outcome(False, "지금 앞에 있는 창이 브라우저가 아니에요. 페이지 주소를 같이 말씀해 주시거나 브라우저를 앞에 띄워 주세요.")
        ctl = self._part(Kind.ACT)
        if ctl is None:
            return Outcome(False, "키보드를 쓸 수 없어서 페이지 주소를 못 가져와요. 주소를 같이 말씀해 주세요.")
        if not self.gate.allow("copy_keys", "브라우저 주소를 복사하려고 Ctrl+L, Ctrl+C, Esc 를 누를게요 (복사해 둔 글이 바뀌어요)"):
            return Outcome(False, "알겠어요.")
        for k in ("ctrl+l", "ctrl+c", "esc"):
            ctl.call(op="hotkey", key=k)
            t_.sleep(0.15)
        from jarvis.core.clipboard import read_text

        url = (self.clipboard_reader or read_text)().strip()
        if not url.startswith(("http://", "https://")):
            return Outcome(False, "페이지 주소를 못 가져왔어요. 주소를 같이 말씀해 주세요.")
        return self._do_read_web({"url": url, "task": a.get("task") or text}, u, text)

    @staticmethod
    def place_of(box, area) -> str:
        """요소 가운데가 화면(또는 창) 9칸 중 어디인지: '오른쪽 위', '가운데' 처럼."""
        l, t, r, b = area
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        w, h = max(1, r - l), max(1, b - t)
        col = ("왼쪽", "가운데", "오른쪽")[min(2, int(3 * (cx - l) / w))]
        row = ("위", "가운데", "아래")[min(2, int(3 * (cy - t) / h))]
        if col == row == "가운데":
            return "가운데"
        if col == "가운데":
            return f"가운데 {row}"
        if row == "가운데":
            return f"{col} 가운데"
        return f"{col} {row}"

    def _do_screen_locate(self, a, u, text) -> Outcome:
        """'화면에서 저장 단추 어디 있어?': 화면 구조(또는 화면 글자)에서 찾아 위치만 말함. 누르지 않음."""
        from jarvis.parts.ocr import PaddleOcrReader
        from jarvis.parts.screen import ScreenWatcher, UiaReader

        want = str(a.get("name") or "").strip()
        if not want:
            return Outcome(False, "무엇을 찾을지 말씀해 주세요.")
        elements, window = [], ""
        uia = self.reg.find(UiaReader)
        if uia is not None and uia.available():
            got = self.reg.use(uia).call()
            elements, window = got["elements"], got.get("window", "")
        if not elements:
            watcher, ocr = self.reg.find(ScreenWatcher), self.reg.find(PaddleOcrReader)
            if watcher is not None and watcher.available() and ocr is not None and ocr.available():
                rgb, offset = self.reg.use(watcher).grab_full()
                elements = self.reg.use(ocr).call(image=rgb, offset=offset)
        if not elements:
            return Outcome(False, "지금 화면에서 단추·글자를 읽지 못했어요 (화면 구조·글자 읽기 부품이 없거나 게임 화면일 수 있어요).")
        self.last_elements = elements   # 이어서 "3번 눌러줘"라고 하시면 그 번호를 누름 (누를 때는 평소 안전 장치)
        low = want.lower().replace(" ", "")
        hits = [e for e in elements if low and low in (e.name or "").lower().replace(" ", "")]
        if not hits:
            return Outcome(False, f"지금 화면{f'({window})' if window else ''}에서 '{want}'을(를) 못 찾았어요.")
        area = (min(e.box[0] for e in elements), min(e.box[1] for e in elements),
                max(e.box[2] for e in elements), max(e.box[3] for e in elements))
        kinds = {"Button": "단추", "Edit": "입력 칸", "Hyperlink": "링크", "MenuItem": "메뉴", "TabItem": "탭", "CheckBox": "체크 칸"}
        lines = [f"- {e.number}번 '{e.name}'{(' ' + kinds[e.kind]) if e.kind in kinds else ''}: {self.place_of(e.box, area)}" for e in hits[:6]]
        head = f"'{want}'이(가) {len(hits)}개 있어요" if len(hits) > 1 else f"'{want}' 찾았어요"
        return Outcome(True, f"{head}{f' ({window} 창 기준)' if window else ''}. 누르지는 않았어요.\n" + "\n".join(lines)
                       + "\n누르려면 '3번 눌러줘'처럼 번호로 말씀해 주세요.")

    def _do_read_screen(self, a, u, text) -> Outcome:
        from jarvis.parts.screen import OllamaVision, ScreenWatcher, UiaReader

        # 1) 가벼운 방법 먼저: 윈도우가 알려 주는 화면 구조
        uia = self.reg.find(UiaReader)
        if uia is not None and uia.available():
            got = self.reg.use(uia).call()
            self.last_elements = got["elements"]
            if self.last_elements:
                lines = [f"{e.number}. [{e.kind}] {e.name}" for e in self.last_elements[:30]]
                return Outcome(True, f"지금 창: {got['window']}\n" + "\n".join(lines))
        # 2) 구조가 안 보이면(게임 등) 화면 글자를 읽고, 그래도 없으면 화면 이해 모델에게 보여 줌
        from jarvis.parts.ocr import PaddleOcrReader

        watcher, vision = self.reg.find(ScreenWatcher), self.reg.find(OllamaVision)
        ocr = self.reg.find(PaddleOcrReader)
        if watcher is not None and watcher.available() and ocr is not None and ocr.available():
            rgb, offset = self.reg.use(watcher).grab_full()
            self.last_elements = self.reg.use(ocr).call(image=rgb, offset=offset)
            if self.last_elements:
                lines = [f"{e.number}. {e.name}" for e in self.last_elements[:30]]
                return Outcome(True, "화면 글자:\n" + "\n".join(lines))
        if watcher is not None and watcher.available():
            png = self.reg.use(watcher).call(force=True)
            if vision is not None and vision.available():
                return Outcome(True, str(self.reg.use(vision).call(png=png)))
            return Outcome(False, "화면은 잡았지만 화면 이해 부품(Ollama 비전 모델)이 꺼져 있어요.")
        return Outcome(False, "화면 보기 부품이 이 PC에 없어요 (pip install jarvis-open[screen]).")

    def _do_act(self, a, u, text) -> Outcome:
        if a.get("op") == "open_app":
            home = self._home_for(a.get("target", ""))
            if home is not None:  # '외출 모드 켜줘', '거실 스탠드 켜줘' 처럼 스마트홈 장면·기기 이름이면 그걸 켬 (조작 부품이 없어도)
                return self._do_home({"op": "act", "device": a.get("target", ""), "action": "on"}, u, text)
        if a.get("op") == "read_text":   # '3번 칸에 뭐라고 써 있어': 읽기만 (쓰지 않음)
            n = int(a.get("number", 0))
            el = next((e for e in self.last_elements if e.number == n), None)
            if el is None:
                return Outcome(False, f"{n}번 요소를 못 찾았어요. 먼저 '화면 봐줘'라고 해 주세요.")
            txt = str(el.name).strip()
            return Outcome(True, f"{n}번({el.kind})에 보이는 글자: '{txt[:200]}'" if txt else f"{n}번에는 읽을 수 있는 글자가 없어요.", {"private": True})
        if a.get("op") == "copy_text":   # '3번 글자 복사해줘': 보여 드린 번호의 글자를 클립보드로 (화면은 건드리지 않음)
            from jarvis.core.clipboard import write_text

            n = int(a.get("number", 0))
            el = next((e for e in self.last_elements if e.number == n), None)
            if el is None:
                return Outcome(False, f"{n}번 요소를 못 찾았어요. 먼저 '화면 봐줘'라고 해 주세요.")
            if not str(el.name).strip():
                return Outcome(False, f"{n}번에는 글자가 없어요.")
            if not (self.clipboard_writer or write_text)(str(el.name)):
                return Outcome(False, "클립보드에 넣지 못했어요.")
            return Outcome(True, f"{n}번 글자 '{str(el.name)[:60]}'을(를) 복사했어요. Ctrl+V 로 붙여 넣을 수 있어요.", {"private": True})
        part = self._part(Kind.ACT)
        if part is None:
            return Outcome(False, "조작 부품이 꺼져 있어요 (pip install jarvis-open[screen]).")
        part.gate = self.gate
        if a.get("op") == "click_here":   # '오른쪽 클릭', '더블클릭': 마우스가 지금 있는 곳
            x, y = getattr(self, "mouse_pos", None) or (None, None)   # 시험에서 넣는 자리
            if x is None:
                try:
                    from pynput.mouse import Controller as _MC

                    x, y = _MC().position
                except Exception:
                    x, y = None, None
            if x is None:
                return Outcome(False, "마우스 자리를 알 수 없어요 (이 PC에서는 마우스를 쓸 수 없어요).")
            op = {"right": "right_click", "double": "double_click"}.get(a.get("button"), "click")
            if not self.gate.allow("click", f"마우스 자리({int(x)}, {int(y)})에서 {'오른쪽 클릭' if op == 'right_click' else ('더블클릭' if op == 'double_click' else '클릭')}"):
                return Outcome(False, "알겠어요, 누르지 않았어요.")
            hand = self._part(Kind.ACT)
            if hand is None:
                return Outcome(False, "화면 조작 부품이 꺼져 있어요.")
            self.reg.use(hand).call(op=op, x=int(x), y=int(y))
            return Outcome(True, {"right_click": "오른쪽 클릭했어요.", "double_click": "더블클릭했어요."}.get(op, "클릭했어요."))
        if a.get("op") in ("type_named", "click_named"):   # 이름으로 찾기: 하나만 맞을 때만 함, 여러 개면 번호로 고르게
            said = str(a.get("name", ""))
            if not self.last_elements:
                self._do_read_screen({}, u, text)
            key = said.replace(" ", "").lower()
            hits = [e for e in self.last_elements if key and key in str(e.name).replace(" ", "").lower()]
            if a["op"] == "type_named":
                hits = [e for e in hits if re.search(r"(edit|combo|text|search|입력)", str(e.kind), re.I)] or hits
            if not hits:
                return Outcome(False, f"화면에서 '{said}'을(를) 못 찾았어요." + ("" if self.last_elements else " 화면 보기 부품이 안 보여요 ('화면 봐줘'로 확인해 주세요)."))
            if len(hits) > 1:
                return Outcome(False, f"'{said}'이(가) {len(hits)}개 있어요. 번호로 말해 주세요: " + ", ".join(f"{e.number}번 '{e.name[:20]}'" for e in hits[:6]))
            e = hits[0]
            if a["op"] == "click_named":
                return self._do_act({"op": "click", "number": e.number}, u, text)
            return self._do_act({"op": "type_into", "number": e.number, "text": a.get("text", ""), "submit": a.get("submit", False)}, u, text)
        if a.get("op") == "click_many":   # '2번이랑 3번 눌러줘': 무엇을 누를지 한 번 묻고 차례로
            nums = [int(n) for n in a.get("numbers", [])]
            els = [next((e for e in self.last_elements if e.number == n), None) for n in nums]
            missing = [n for n, e in zip(nums, els) if e is None]
            if missing:
                return Outcome(False, f"{', '.join(map(str, missing))}번 요소를 못 찾았어요. 먼저 '화면 봐줘'라고 해 주세요.")
            if not self.gate.allow("click_many", "차례로 누를까요? " + ", ".join(f"{e.number}번 '{e.name[:20]}'" for e in els)):
                return Outcome(False, "알겠어요, 누르지 않았어요.")
            done = []
            for e in els:
                x, y = e.center
                if not part.call(op="click", x=x, y=y):
                    return Outcome(False, f"{', '.join(done) or '아무것도'} 누른 뒤 멈췄어요.")
                done.append(f"{e.number}번")
                time.sleep(self.open_wait / 5)
            return Outcome(True, f"{', '.join(done)}을(를) 차례로 눌렀어요.")
        if a.get("op") in ("clear_field", "click_then"):
            n = int(a.get("number", 0))
            el = next((e for e in self.last_elements if e.number == n), None)
            if el is None:
                return Outcome(False, f"{n}번 요소를 못 찾았어요. 먼저 '화면 봐줘'라고 해 주세요.")
            x, y = el.center
            if a["op"] == "clear_field":   # 써 둔 글이 없어지니 늘 먼저 물음
                if not self.gate.allow("clear_field", f"{n}번 '{el.name[:30]}' 칸의 글자를 모두 지울까요? (Ctrl+A 다음 Delete)"):
                    return Outcome(False, "알겠어요, 칸을 그대로 뒀어요.")
                ok = part.call(op="click", x=x, y=y) and part.call(op="hotkey", key="ctrl+a") and part.call(op="key", key="delete")
                return Outcome(ok, f"{n}번 칸의 글자를 지웠어요. 되살리려면 바로 '실행 취소해줘'(Ctrl+Z)라고 해 보세요." if ok else "멈춘 상태라 하지 않았어요.")
            key, label = str(a.get("key", "")), str(a.get("label", ""))
            if key == "ctrl+w" and not self.gate.allow("close_tab", f"{n}번을 누른 뒤 탭을 닫을까요? (Ctrl+W)"):
                return Outcome(False, "알겠어요, 하지 않았어요.")
            stop = None if key == "ctrl+w" else self._key_check(key)
            if stop is not None:
                return stop
            ok = part.call(op="click", x=x, y=y) and part.call(op="hotkey" if "+" in key else "key", key=key)
            return Outcome(ok, f"{n}번({el.name})을 누르고 {label}을(를) 눌렀어요." if ok else "멈춘 상태라 하지 않았어요.")
        if a.get("op") in ("click", "double_click", "right_click", "type_into", "hover"):
            n = int(a.get("number", 0))
            el = next((e for e in self.last_elements if e.number == n), None)
            if el is None:
                return Outcome(False, f"{n}번 요소를 못 찾았어요. 먼저 '화면 봐줘'라고 해 주세요.")
            x, y = el.center
            op = a["op"]
            said = str(a.get("name") or "").strip()
            if said and said.replace(" ", "").lower() not in str(el.name).replace(" ", "").lower():   # '2번 확인 눌러줘'인데 2번이 '삭제'면 안 누름
                return Outcome(False, f"{n}번은 '{el.name}'이에요. '{said}'이(가) 아니라서 누르지 않았어요. 맞으면 '{n}번 눌러줘'라고 해 주세요.")
            if op == "type_into":   # 칸을 누르고 쓰기 (엔터는 말했을 때만)
                txt = str(a.get("text", ""))
                if not txt:
                    return Outcome(False, "무엇을 쓸지 말씀해 주세요.")
                ok = part.call(op="click", x=x, y=y) and part.call(op="type", text=txt)
                if ok and a.get("submit"):
                    ok = part.call(op="key", key="enter")
                return Outcome(ok, f"{n}번({el.name}) 칸에 '{txt[:40]}'을(를) 썼어요" + (" (엔터까지)" if a.get("submit") else "") + "." if ok else "멈춘 상태라 쓰지 않았어요.")
            ok = part.call(op=op, x=x, y=y)
            word = {"click": "눌렀어요", "double_click": "두 번 눌렀어요", "right_click": "오른쪽 단추로 눌렀어요",
                    "hover": "가리키게 마우스를 올렸어요 (누르지 않음)"}[op]
            return Outcome(ok, f"{n}번({el.name})을 {word}." if ok else "멈춘 상태라 하지 않았어요.")
        op = a.get("op")
        if op == "type":
            ok = part.call(op="type", text=a.get("text", ""))
            return Outcome(ok, "입력했어요." if ok else "멈춘 상태라 입력하지 않았어요.")
        if op == "open_type":   # 열고, 그 이름이 들어간 창이 앞에 왔을 때만 씀 (다른 창에 쓰지 않게)
            target, txt = str(a.get("target", "")), str(a.get("text", ""))
            if not part.call(op="open_app", target=target):
                return Outcome(False, "멈춘 상태라 열지 않았어요.")
            read = self.fg_reader
            if read is None:
                from jarvis.core.foreground import foreground as read
            title = ""
            for _ in range(10):
                time.sleep(self.open_wait)
                title = str((read() or {}).get("title", ""))
                if target.replace(" ", "") in title.replace(" ", ""):
                    break
            else:
                return Outcome(False, f"'{target}'을(를) 열었는데 앞에 그 창이 안 보여서 쓰지 않았어요 (지금 앞 창: '{title[:40]}').")
            ok = part.call(op="type", text=txt)
            return Outcome(ok, f"'{target}'을(를) 열고 '{txt[:40]}'을(를) 썼어요." if ok else "멈춘 상태라 쓰지 않았어요.")
        if op == "open_url":   # '크롬에서 네이버 열어줘', 'naver.com 열어줘': 정해 둔 주소이거나 정결 님이 말한 주소만
            url = str(a.get("url", ""))
            if not re.match(r"^https://[A-Za-z0-9.-]+(/\S*)?$", url):
                return Outcome(False, "열 주소가 이상해요. 'naver.com 열어줘'처럼 말해 주세요.")
            if not self.gate.allow("open_url", f"{url} 열기"):
                return Outcome(False, "알겠어요, 열지 않았어요.")
            ok = part.call(op="open_url", target=url)
            said = str(a.get("label") or "")
            return Outcome(ok, (f"{said}를 열었어요." if said else f"{url} 을(를) 열었어요.") if ok else "멈춘 상태라 열지 않았어요.")
        if op == "open_app":
            try:
                ok = part.call(op="open_app", target=a.get("target", ""))
            except FileNotFoundError as e:   # 시작 메뉴에도 없는 이름: 열었다고 하지 않음
                return Outcome(False, f"{e}. 시작 메뉴에 보이는 이름 그대로 말씀해 주세요 (예: 'Notion 열어줘').")
            return Outcome(ok, f"'{a.get('target', '')}'을(를) 열었어요." if ok else "멈춘 상태라 열지 않았어요.")
        if op == "hotkey":
            stop = self._key_check(a.get("key", ""))   # 'alt+f4 눌러'는 전에는 묻지 않고 프로그램을 닫았음
            if stop is not None:
                return stop
            ok = part.call(op="hotkey", key=a.get("key", ""))
            return Outcome(ok, f"{a.get('key')}를 눌렀어요." if ok else "멈춘 상태라 누르지 않았어요.")
        if op == "shortcut":
            return self._shortcut(part, a)
        if op == "hscroll":
            n = int(a.get("amount", 5))
            ok = part.call(op="hscroll", amount=n)
            return Outcome(ok, f"{'오른쪽' if n > 0 else '왼쪽'}으로 스크롤했어요." if ok else "멈춘 상태라 하지 않았어요.")
        if op == "scroll":
            ok = part.call(op="scroll", amount=int(a.get("amount", -5)))
            return Outcome(ok, "스크롤했어요." if ok else "멈춘 상태라 스크롤하지 않았어요.")
        return Outcome(False, "어떤 조작인지 모르겠어요.")

    # --- 메일 ------------------------------------------------------------
    def _mail_private(self) -> bool:
        """메일 본문을 학습 재료로 남기지 않을지 (설정 connect.learn_from_mail, 기본은 안 남김)."""
        return not getattr(self, "learn_from_mail", False)

    last_read_mail: dict | None = None

    def _mail_mark(self, hub, a) -> Outcome:
        """'2번 메일 읽음으로 해줘', '안 읽은 메일 다 읽음 표시해줘'. 여러 통은 먼저 물음. 메일은 지우거나 옮기지 않음."""
        flag = a.get("flag") == "flagged"
        seen = bool(a.get("on", True)) if flag else bool(a.get("seen", True))
        word = ("별표" if seen else "별표 뺌") if flag else ("읽음" if seen else "안 읽음")
        if a.get("number"):
            m = self._mail_pick(int(a["number"]))
            if m is None:
                return Outcome(False, "몇 번 메일인지 모르겠어요. 먼저 '메일 확인해줘'라고 해 주세요.")
            targets = [m]
        elif a.get("all") and seen and not flag:
            r = hub.call(op="recent", limit=50, unread_only=True)
            targets = r["items"]
            if not targets:
                return Outcome(True, "안 읽은 메일이 없어요.")
        else:
            return Outcome(False, f"어느 메일을 {word}(으)로 할지 번호로 말씀해 주세요 (예: '2번 메일 {word}으로 해줘').")
        detail = f"{len(targets)}통을 {word}(으)로 표시: " + ", ".join(f"{t.get('sender', '')} - {t.get('subject', '')[:30]}" for t in targets[:5]) \
            + (f" 외 {len(targets) - 5}통" if len(targets) > 5 else "")
        if not self.gate.allow("mail_mark_many" if len(targets) > 1 else "mail_mark", detail):
            return Outcome(False, "알겠어요, 바꾸지 않았어요.")
        n, errs = 0, []
        by_acc: dict[str, list[str]] = {}
        for t in targets:
            by_acc.setdefault(t["account"], []).append(str(t["uid"]))
        for acc, uids in by_acc.items():
            try:
                n += hub.call(op="set_flagged", account=acc, uids=uids, on=seen) if flag else hub.call(op="set_seen", account=acc, uids=uids, seen=seen)
            except Exception as e:
                errs.append(f"{acc}: {e}")
        if flag:
            out = f"메일 {n}통에 별표를 {'달았어요' if seen else '뺐어요'} (지우거나 옮기지 않았어요)." + (" '별표 메일만 보여줘'로 모아 볼 수 있어요." if seen and n else "")
            return Outcome(n > 0, out + (("\n못 한 계정: " + "; ".join(errs)) if errs else ""))
        out = f"메일 {n}통을 {word}(으)로 표시했어요 (지우거나 옮기지 않았어요)."
        if seen and n:
            out += " 되돌리려면 '2번 메일 안 읽음으로 해줘'처럼 말씀해 주세요."
        return Outcome(n > 0, out + (("\n못 한 계정: " + "; ".join(errs)) if errs else ""))

    def _mail_attach_save(self, hub, a) -> Outcome:
        """'2번 메일 첨부 파일 저장해줘'. 덮어쓰지 않음, 실행될 수 있는 파일은 먼저 물음."""
        from pathlib import Path as P_

        from jarvis.mind import mailattach
        from jarvis.mind.organize import downloads_dir

        n = int(a.get("number") or 0)
        m = self._mail_pick(n) if n else self.last_read_mail
        if m is None:
            return Outcome(False, "몇 번 메일인지 모르겠어요. 먼저 '메일 확인해줘'라고 해 주세요.")
        parts = hub.call(op="attachments", account=m["account"], uid=m["uid"])
        if not parts:
            return Outcome(False, f"'{m.get('subject', '')}' 메일에는 첨부 파일이 없어요.")
        only = str(a.get("only") or "").strip().lower()
        if only:
            parts = [p for p in parts if only in p[0].lower()]
            if not parts:
                return Outcome(False, f"'{a.get('only')}' 이(가) 들어간 첨부 파일이 없어요.")
        folder = P_(getattr(self.app.cfg.connect, "mail_attach_dir", "") or (downloads_dir() / "자비스 메일 첨부")) if self.app else downloads_dir() / "자비스 메일 첨부"
        risky = [p for p in parts if mailattach.is_risky(p[0])]
        safe = [p for p in parts if not mailattach.is_risky(p[0])]
        sender = m.get("sender", "")
        if risky and not self.gate.allow("mail_attachment_risky",
                                         f"실행될 수 있는 첨부 파일이에요. 저장할까요? (보낸 사람: {sender})\n"
                                         + "\n".join(f"- {nm} ({len(b) // 1024}KB)" for nm, b in risky)
                                         + "\n모르는 사람이 보낸 거면 열지 마세요."):
            risky = []
            if not safe:
                return Outcome(False, "알겠어요, 저장하지 않았어요.")
        if safe and not self.gate.allow("mail_attachment_save", f"첨부 파일 {len(safe)}개를 {folder} 에 저장"):
            safe = []
        saved = mailattach.save(folder, safe + risky)
        if not saved:
            return Outcome(False, "저장하지 않았어요.")
        lines = [f"- {p.name} ({p.stat().st_size // 1024}KB)" for p in saved]
        return Outcome(True, f"첨부 파일 {len(saved)}개를 {folder} 에 저장했어요 (같은 이름이 있으면 덮어쓰지 않고 새 이름으로):\n" + "\n".join(lines))

    def _mail_pick(self, n: int) -> dict | None:
        return self.last_mails[n - 1] if 1 <= n <= len(self.last_mails) else None

    def _mail_list_text(self, items: list[dict], title: str) -> str:
        self.last_mails = items
        lines = [title] + [f"{i}. {m['sender']} - {m['subject']} ({m['date']}, {m['account']})" for i, m in enumerate(items, 1)]
        return "\n".join(lines) + "\n'2번 메일 읽어줘'처럼 말하면 내용을 보여 드려요."

    def _do_mail(self, a, u, text) -> Outcome:
        from jarvis.mind.understand import mail_args

        hub = self._part(Kind.MAIL)
        if hub is None:
            return Outcome(False, "연결된 메일 계정이 없어요. `연결.bat`(jarvis 연결)에서 메일 계정을 추가해 주세요.")
        if not a.get("op"):
            a = {**mail_args(text), **a}
        op = a["op"]
        if op == "notyet":   # '방금 메일 전달해줘': 하지 않는 일
            return Outcome(False, str(a.get("say") or "그건 아직 못 해요."))
        if op == "attach":   # '첨부 파일 있는 메일 찾아줘' (전에는 제목에서 '첨부 파일 있는'을 찾았음)
            r = hub.call(op="attach", limit=10)
            err = ("\n(못 읽은 계정: " + "; ".join(r["errors"]) + ")") if r["errors"] else ""
            if not r["items"]:
                return Outcome(not r["errors"], "첨부 파일이 있는 메일이 없어요 (최근 30일, 계정마다 최근 200통까지 봄)." + err)
            return Outcome(True, self._mail_list_text(r["items"], f"첨부 파일이 있는 메일 {len(r['items'])}통 (최근 30일)") + "\n'1번 메일 첨부 파일 저장해줘'처럼 말하면 받아 둬요." + err)
        if op == "flagged":   # '중요한 메일 있어?': 별표·깃발(IMAP \Flagged) 표시한 메일
            r = hub.call(op="flagged", limit=10)
            err = ("\n(못 읽은 계정: " + "; ".join(r["errors"]) + ")") if r["errors"] else ""
            if not r["items"]:
                return Outcome(not r["errors"], "별표(중요) 표시한 메일이 없어요 (최근 30일)." + err)
            return Outcome(True, self._mail_list_text(r["items"], f"별표(중요) 표시한 메일 {len(r['items'])}통 (최근 30일)") + err)
        if op in ("recent", "search"):
            r = hub.call(op=op, limit=int(a.get("limit", 10)), unread_only=a.get("unread_only", True), query=a.get("query", ""))
            items, err = r["items"], ("\n(못 읽은 계정: " + "; ".join(r["errors"]) + ")") if r["errors"] else ""
            if not items:
                what = "안 읽은 새 메일이 없어요." if op == "recent" else f"'{a.get('query', '')}' 메일을 못 찾았어요 (최근 60일)."
                return Outcome(not r["errors"], what + err)
            title = f"안 읽은 메일 {len(items)}통" if op == "recent" and a.get("unread_only", True) else f"메일 {len(items)}통"
            return Outcome(True, self._mail_list_text(items, title) + err)
        if op == "count":   # '메일 몇 개 왔어': 숫자만
            who = str(a.get("name") or "")
            r = hub.call(op="count", name=who, today=bool(a.get("today")), unread_only=bool(a.get("unread_only", True)), days=14 if who else 7)
            err = ("\n(못 읽은 계정: " + "; ".join(r["errors"]) + ")") if r["errors"] else ""
            if who:
                what = f"최근 2주 동안 '{who}'이(가) 보낸 메일"
            elif a.get("today"):
                what = "오늘 온 메일 (읽은 것 포함)"
            else:
                what = "최근 7일 동안 안 읽은 메일"
            return Outcome(not (r["errors"] and not r["count"]), f"{what}은 {r['count']}통이에요." + err)
        if op == "day":   # '어제 온 메일 보여줘', '이번 주 메일': 그 기간 전부. 서버 날짜 검색(BEFORE)은 안 쓰고 메일 날짜로 골라냄
            from datetime import datetime as dt_, timedelta as td_

            today = dt_.now().date()
            when = a.get("when", "today")
            if when == "week":
                first = today - td_(days=today.weekday())
                days, label = (today - first).days + 1, "이번 주"
                keep = {(first + td_(days=i)).strftime("%m-%d") for i in range(days)}
            elif when == "lastweek":
                first = today - td_(days=today.weekday() + 7)
                days, label = (today - first).days + 1, "지난주"
                keep = {(first + td_(days=i)).strftime("%m-%d") for i in range(7)}
            else:
                back = {"today": 0, "yesterday": 1, "2days": 2}.get(when, 0)
                days, label = back + 1, {"today": "오늘", "yesterday": "어제", "2days": "그저께"}[when if when in ("today", "yesterday", "2days") else "today"]
                keep = {(today - td_(days=back)).strftime("%m-%d")}
            r = hub.call(op="recent", limit=60, unread_only=False, days=days + 1)
            items = [i for i in r["items"] if str(i.get("date", ""))[:5] in keep]
            err = ("\n(못 읽은 계정: " + "; ".join(r["errors"]) + ")") if r["errors"] else ""
            if not items:
                return Outcome(not r["errors"], f"{label} 온 메일이 없어요." + err)
            items = sorted(items, key=lambda i: str(i.get("date", "")), reverse=True)[:20]
            return Outcome(True, self._mail_list_text(items, f"{label} 온 메일 {len(items)}통 (읽은 것 포함)") + err)
        if op == "unanswered":
            return Outcome(False, "답장했는지는 아직 알아보지 못해요 (메일 서버의 '답장함' 표시를 아직 읽지 않아요). "
                                  "'안 읽은 메일 보여줘'로 보시고 '2번 메일에 답장해줘'처럼 말해 주세요.")
        if op == "no_promo":   # 광고·보내기 전용 메일은 목록에서만 뺌 (지우거나 읽음으로 바꾸지 않음)
            r = hub.call(op="recent", limit=40, unread_only=False, days=7)
            promo = re.compile(r"(no-?reply|noreply|donotreply|do-not-reply|newsletter|news@|marketing|\(광고\)|\[광고\]|광고|이벤트|할인|쿠폰|구독\s*해지|unsubscribe)", re.I)
            items = [i for i in r["items"] if not promo.search(f"{i.get('sender', '')} {i.get('subject', '')}")]
            err = ("\n(못 읽은 계정: " + "; ".join(r["errors"]) + ")") if r["errors"] else ""
            if not items:
                return Outcome(not r["errors"], "최근 7일 메일 중 광고를 빼면 남는 메일이 없어요." + err)
            n_out = len(r["items"]) - len(items)
            return Outcome(True, self._mail_list_text(items[:20], f"최근 7일 메일 {len(items)}통 (광고·보내기 전용 {n_out}통 뺌)") + err)
        if op == "attach_list":   # '2번 메일 첨부 파일 뭐야': 이름만 (저장하지 않음, 메일을 읽음으로 바꾸지 않음)
            m = self._mail_pick(int(a.get("number", 0)))
            if m is None:
                return Outcome(False, "몇 번 메일인지 모르겠어요. 먼저 '메일 확인해줘'라고 해 주세요.")
            full = hub.call(op="read", account=m["account"], uid=m["uid"])
            names = full.get("attachments") or []
            if not names:
                return Outcome(True, f"{a.get('number')}번 메일에는 첨부 파일이 없어요.")
            return Outcome(True, f"{a.get('number')}번 메일 첨부 파일 {len(names)}개:\n" + "\n".join(f"- {n}" for n in names)
                           + f"\n저장하려면 '{a.get('number')}번 메일 첨부 파일 저장해줘'라고 해 주세요.")
        if op == "delete_refuse":
            return Outcome(False, "메일 지우기는 하지 않아요 (잘못 지우면 되돌리기 어려워서요). 메일 앱에서 직접 지워 주세요. "
                                  "'2번 메일 읽음으로 해줘'처럼 읽음 표시는 할 수 있어요.")
        if op == "info":   # '2번 메일 누가 보냈어': 보여 드린 목록에서만 (서버에 다시 묻지 않음)
            m = self._mail_pick(int(a.get("number", 0))) if a.get("number") else getattr(self, "last_read_mail", None)
            if m is None:
                return Outcome(False, "몇 번 메일인지 모르겠어요. 먼저 '메일 확인해줘'라고 해 주세요.")
            return Outcome(True, (f"{a.get('number')}번 메일" if a.get("number") else "방금 읽은 메일") + f"\n보낸 사람: {m['sender']}\n받은 때: {m['date']}\n제목: {m['subject']}\n계정: {m['account']}")
        if op == "attach_save":
            return self._mail_attach_save(hub, a)
        if op == "mark":
            return self._mail_mark(hub, a)
        if op == "archive_refuse":
            return Outcome(False, "메일을 보관함이나 다른 편지함으로 옮기기는 아직 못 해요 (메일은 옮기거나 지우지 않아요). 별표는 할 수 있어요: '2번 메일 별표 해줘'.")
        if op == "sent":
            days = int(a.get("days", 7))
            r = hub.call(op="sent", days=days, limit=10)
            err = ("\n(못 읽은 계정: " + "; ".join(r["errors"]) + ")") if r["errors"] else ""
            if not r["items"]:
                return Outcome(not r["errors"], f"최근 {days}일 동안 보낸 메일이 없어요." + err)
            self.last_mails = []   # 보낸 메일은 번호로 읽기·답장하지 않음 (받은 메일 목록과 섞이지 않게)
            lines = [f"보낸 메일 {len(r['items'])}통 (최근 {days}일)"] + [f"- 받는 사람 {m['sender']} - {m['subject']} ({m['date']}, {m['account']})" for m in r["items"]]
            return Outcome(True, "\n".join(lines) + err)
        if op == "notify_state":   # '메일 오면 알려줘'
            on = bool(self.app.cfg.connect.notify_new_mail)
            return Outcome(True, "새 메일이 오면 보낸 사람과 제목을 먼저 알려 드려요. 지금 켜져 있어요. 특정한 분만 꼭 알리려면 '김팀장 메일 오면 바로 알려줘'라고 해 주세요."
                           if on else "새 메일 알림이 꺼져 있어요 (설정의 notify_new_mail). 특정한 분 메일만 알리려면 '김팀장 메일 오면 바로 알려줘'라고 해 주세요.")
        if op == "read_latest":   # '가장 최근 메일 읽어줘': 읽었든 안 읽었든 가장 최근 것
            r = hub.call(op="recent", limit=10, unread_only=False)
            if not r["items"]:
                return Outcome(True, "받은 메일이 없어요.")
            self.last_mails = r["items"]
            a, op = {"op": "read", "number": 1}, "read"
        if op == "read" and int(a.get("number") or 0) == -1:   # '마지막 메일 읽어줘': 보여 드린 목록의 마지막
            if not getattr(self, "last_mails", None):
                r = hub.call(op="recent", limit=10, unread_only=True)
                self.last_mails = r["items"]
            if not self.last_mails:
                return Outcome(True, "안 읽은 메일이 없어요.")
            a = dict(a, number=len(self.last_mails))
        if op == "read" and not a.get("number"):   # '방금 메일 요약해줘': 방금 읽은 메일, 없으면 가장 최근 안 읽은 메일
            m = getattr(self, "last_read_mail", None)
            if m is None:
                r = hub.call(op="recent", limit=10, unread_only=True)
                if not r["items"]:
                    return Outcome(True, "안 읽은 메일이 없어요. '메일 확인해줘'라고 하시면 최근 메일을 보여 드려요.")
                self.last_mails = r["items"]
                m = r["items"][0]
            self.last_mails = [m] + [x for x in self.last_mails if x is not m]
            a = dict(a, number=1)
        if op == "from":
            who = str(a.get("name", "")).strip()
            r = hub.call(op="from", name=who, days=14, limit=10)
            if a.get("read") and r["items"]:   # '김팀장 메일 읽어줘': 그 사람이 보낸 가장 최근 메일을 읽음
                self.last_mails = r["items"]
                a = {"op": "read", "number": 1, "summary": a.get("summary")}
                op = "read"
                more = len(r["items"]) - 1
                res = self._do_mail(a, u, text)
                if res.ok and more > 0:
                    return Outcome(True, f"'{who}' 메일 {len(r['items'])}통 중 가장 최근 것이에요. 다른 건 '2번 메일 읽어줘'처럼 말해 주세요.\n\n" + res.say)
                return res
        if op == "from":
            err = ("\n(못 읽은 계정: " + "; ".join(r["errors"]) + ")") if r["errors"] else ""
            if not r["items"]:
                try:   # '배송 메일 있어?': 보낸 사람이 아니면 제목으로 다시 찾음 (메일 부품 search 는 제목·보낸 사람만 봄)
                    s2 = hub.call(op="search", query=who, days=14, limit=10) if who else {"items": []}
                except Exception:
                    s2 = {"items": []}
                if s2.get("items"):
                    self.last_mails = s2["items"]
                    return Outcome(True, self._mail_list_text(s2["items"], f"'{who}'이(가) 보낸 메일은 없고, 제목에 '{who}'이(가) 들어간 메일 {len(s2['items'])}통") + err)
                return Outcome(not r["errors"], f"최근 2주 동안 '{who}'이(가) 보낸 메일이 없어요 (보낸 사람 이름·주소와 제목으로 찾음)." + err)
            unread = sum(1 for i in r["items"] if not i.get("seen"))
            title = f"'{who}' 메일 {len(r['items'])}통 (최근 2주" + (f", 안 읽은 것 {unread}통)" if unread else ")")
            return Outcome(True, self._mail_list_text(r["items"], title) + err)
        if op == "read":
            if not self.last_mails and int(a.get("number", 0) or 0) > 0:   # '세 번째 메일 읽어줘'를 목록 없이: '메일 확인'과 같은 목록(안 읽은 것)으로
                self.last_mails = hub.call(op="recent", limit=10, unread_only=True)["items"]
            m = self._mail_pick(int(a.get("number", 0)))
            if m is None:
                return Outcome(False, f"{a.get('number')}번 메일이 없어요. 목록에는 {len(self.last_mails)}통이 있어요 ('메일 확인해줘'로 번호 확인)."
                               if self.last_mails else "몇 번 메일인지 모르겠어요. 먼저 '메일 확인해줘'라고 해 주세요.")
            self.last_read_mail = m
            full = hub.call(op="read", account=m["account"], uid=m["uid"])
            body = full["text"][:3000]
            att = ("\n첨부: " + ", ".join(full["attachments"])) if full["attachments"] else ""
            out = f"보낸 사람: {full['from']}\n제목: {full['subject']}\n\n{body}{att}"
            lang = self._part(Kind.LANGUAGE)
            if a.get("summary") and lang is None:
                return Outcome(True, "요약은 언어 부품(Ollama)이 켜져 있어야 해요. 대신 내용을 보여 드려요.\n\n" + out)
            if a.get("translate"):   # '2번 메일 번역해': 이 PC의 언어 부품으로만 (메일 내용을 밖으로 보내지 않음)
                if lang is None:
                    return Outcome(True, "번역은 언어 부품(Ollama)이 켜져 있어야 해요. 대신 내용을 보여 드려요.\n\n" + out)
                tr = str(lang.call(mode="chat", text="이 메일을 한국어로 번역해줘 (이미 한국어면 영어로). 없는 내용은 쓰지 마.",
                                   context=f"[메일]\n제목: {full['subject']}\n{full['text'][:8000]}", private=self._mail_private()))
                return Outcome(True, f"번역:\n{tr}\n\n---\n" + out)
            if lang is not None and (len(full["text"]) > 1500 or a.get("summary")):
                try:
                    summary = str(lang.call(mode="chat", text="이 메일을 세 줄로 요약해줘. 해야 할 일과 기한이 있으면 꼭 넣어.",
                                            context=f"[메일]\n제목: {full['subject']}\n{full['text'][:8000]}", private=self._mail_private()))
                    out = f"요약:\n{summary}\n\n---\n" + out
                except Exception:
                    pass
            return Outcome(True, out)
        if op in ("send", "reply"):
            return self._mail_send(hub, a, text)
        if op in ("vip_add", "vip_remove", "vip_list"):
            from jarvis.mind import mailvip

            d = self.data_dir
            if op == "vip_list":
                vs = mailvip.load(d)
                return Outcome(True, ("새 메일이 오면 먼저 알릴 사람: " + ", ".join(vs)) if vs else "먼저 알릴 사람이 없어요. '김팀장 메일 오면 바로 알려줘'처럼 말해 주세요.")
            name = str(a.get("name") or "").strip()
            if not name:
                return Outcome(False, "누구 메일인지 말해 주세요.")
            if op == "vip_add":
                mailvip.add(d, name)
                note = "" if self.app.cfg.connect.notify_new_mail else " (새 메일 알림을 꺼 두셔도 이 사람 메일은 알려요)"
                return Outcome(True, f"'{name}' 메일이 오면 바로 알려 드릴게요. 보낸 사람 이름이나 주소에 '{name}'이 들어가면 알려요.{note}")
            return Outcome(True, f"'{name}' 을(를) 먼저 알릴 사람에서 뺐어요." if mailvip.remove(d, name) else f"'{name}' 은(는) 목록에 없어요.")
        if op in ("to_calendar", "to_todo"):
            return self._mail_to_plan(hub, op, int(a.get("number", 0)))
        return Outcome(False, "메일로 무엇을 할지 모르겠어요.")

    def _mail_to_plan(self, hub, op: str, number: int) -> Outcome:
        """'1번 메일 일정에 넣어줘' / '2번 메일 할 일로 만들어줘'.
        메일에 실제로 적힌 날짜·시각만 쓴다 (언어 부품이 뽑은 근거 문장이 메일에 그대로 있어야 함). 일정은 넣기 전에 묻는다."""
        from datetime import datetime as dt_, timedelta as td_

        m = self._mail_pick(number) if number else getattr(self, "last_read_mail", None)   # '이 메일 일정에 넣어줘': 방금 읽은 메일
        if m is None:
            return Outcome(False, "몇 번 메일인지 모르겠어요. 먼저 '메일 확인해줘'라고 해 주세요.")
        full = hub.call(op="read", account=m["account"], uid=m["uid"])
        body = f"제목: {full['subject']}\n{full['text'][:6000]}"
        lang = self._part(Kind.LANGUAGE)
        info: dict = {}
        if lang is not None:
            try:
                info = lang.call(mode="json", private=self._mail_private(), content=body, text=(
                    f"오늘은 {dt_.now():%Y-%m-%d}. 이 메일에서 정결 님이 할 일이나 가야 할 일정 하나를 뽑아라. "
                    'JSON: {"title": 짧은 제목, "date": "YYYY-MM-DD" 또는 "", "start": "HH:MM" 또는 "", "end": "HH:MM" 또는 "", '
                    '"location": 장소 또는 "", "evidence": 날짜·시각이 적힌 메일 문장을 그대로 복사}. 메일에 없는 날짜는 비워라.')) or {}
            except Exception as e:
                log.info("메일에서 일정 뽑기 실패: %s", e)
        title = str(info.get("title") or full["subject"] or "메일 일").strip()[:60]
        ev = re.sub(r"\s+", " ", str(info.get("evidence") or "")).strip()
        grounded = bool(ev) and ev in re.sub(r"\s+", " ", body)
        day = None
        if grounded and re.match(r"\d{4}-\d{2}-\d{2}$", str(info.get("date") or "")):
            try:
                day = dt_.strptime(info["date"], "%Y-%m-%d")
            except ValueError:
                day = None
        def hm(v):
            mm = re.match(r"(\d{1,2}):(\d{2})$", str(v or ""))
            return (int(mm.group(1)), int(mm.group(2))) if mm and int(mm.group(1)) < 24 else None
        st, en = hm(info.get("start")), hm(info.get("end"))
        if op == "to_todo":
            due = day.replace(hour=st[0], minute=st[1]) if (day and st) else (day.replace(hour=23, minute=59) if day else None)
            tid = self.memory.add_todo(title, due.timestamp() if due else None)
            when = f" (기한 {due:%m}월 {due:%d}일 {due:%H:%M}, 메일: \"{ev[:60]}\")" if due else " (메일에 기한이 안 보여서 기한 없이)"
            return Outcome(True, f"할 일 {tid}번으로 넣었어요: {title}{when}")
        cal = self._part(Kind.CALENDAR)
        if cal is None:
            return Outcome(False, "연결된 캘린더가 없어요. `연결.bat`에서 캘린더를 추가해 주세요.")
        if day is None or st is None:
            return Outcome(False, f"'{full['subject']}' 메일에서 날짜와 시각을 확실히 찾지 못했어요. '내일 오후 3시 {title} 일정 추가해줘'처럼 말해 주세요.")
        start = day.replace(hour=st[0], minute=st[1])
        end = day.replace(hour=en[0], minute=en[1]) if en and (en[0], en[1]) > st else start + td_(hours=1)
        loc = str(info.get("location") or "").strip()
        detail = f"메일 '{full['subject'][:40]}'에서 찾은 일정을 넣을까요?\n{start:%m-%d %H:%M}~{end:%H:%M} {title}" + (f" @{loc}" if loc else "") + f"\n근거: \"{ev[:100]}\""
        if not self.gate.allow("calendar_add_from_mail", detail):   # 메일에서 뽑은 일정은 늘 묻기 (ASK)
            return Outcome(False, "알겠어요, 일정은 넣지 않았어요.")
        r = cal.call(op="add", title=title, start=start, end=end, account="")
        from jarvis.mind.when import ko_day

        return Outcome(True, f"{r['account']}에 일정을 넣었어요: {ko_day(start)} {start:%H:%M}~{end:%H:%M} {title}")

    def _mail_send(self, hub, a, text) -> Outcome:
        import re as re_

        orig = None
        if a["op"] == "reply":
            n = int(a.get("number", 0) or 0)
            m = self._mail_pick(n) if n else getattr(self, "last_read_mail", None)   # 번호가 없으면 방금 읽은 메일
            named = re_.match(r"^\s*(\S{1,10}?)\s*(님|씨)?\s*(한테|에게|께|에)\s", text)
            if not n and named and not re_.fullmatch(r"(거기|그거|그|이|방금|아까|그\s*사람|그분|메일|이메일|\d+\s*번|\d+번\s*메일)", named.group(1)):
                if m is None:   # '김팀장한테 답장해줘': 방금 읽은 메일이 없으면 그 사람이 보낸 가장 최근 메일 (전에는 먼저 메일을 열어야 했음). 방금 읽은 게 다른 사람 메일이면 아래에서 멈춤
                    got = hub.call(op="from", name=named.group(1), limit=5)
                    items = sorted(got.get("items") or [], key=lambda x: str(x.get("date", "")), reverse=True)
                    if items:
                        m = items[0]
                    elif m is None:
                        return Outcome(False, f"최근 2주 동안 '{named.group(1)}'이(가) 보낸 메일을 못 찾아서 답장할 곳을 모르겠어요 (보낸 사람 이름·주소로 찾음).")
            if m is None:
                return Outcome(False, "몇 번 메일에 답장할지 모르겠어요. 먼저 '메일 확인해줘'라고 해 주세요.")
            if re_.search(r"(이따|나중에|있다가|면\s*안|어떡|어떻게|해도\s*(돼|될까|되나)|할까|하지\s*마|말아|\?\s*$)", text):
                return Outcome(False, "지금 답장하라는 말이 아닌 것 같아서 보내지 않았어요. 보내려면 '김팀장한테 알겠다고 답장해줘'처럼 말씀해 주세요.")   # '답장해 이따가', '답장해면 안 돼'
            orig = hub.call(op="read", account=m["account"], uid=m["uid"])
            if named and not re_.fullmatch(r"(거기|그거|그|이|방금|아까|그\s*사람|그분)", named.group(1)) \
                    and named.group(1) not in str(orig.get("from", "")):   # 말한 사람과 방금 읽은 메일의 보낸 사람이 다르면 답장하지 않음
                return Outcome(False, f"방금 읽은 메일은 {orig.get('from', '다른 사람')} 이(가) 보낸 거예요. "
                                      f"'{named.group(1)} 메일 읽어줘' 하고 나서 답장해 달라고 해 주세요.")
        lang = self._part(Kind.LANGUAGE)
        to = a.get("to", "")
        if to and to not in text:  # 언어 부품이 지어낸 주소는 쓰지 않는다
            to = ""
        subject, body = a.get("subject", ""), a.get("body", "")
        if lang is not None and not body:
            import email.utils as eu_

            me = getattr(self, "my_name", "") or "나"
            who = eu_.parseaddr(orig["from"])[0] if orig else ""
            who = who or (eu_.parseaddr(orig["from"])[1] if orig else to) or "받는 분"
            ctx = (f"[답장할 메일]\n보낸 사람: {orig['from']}\n제목: {orig['subject']}\n{orig['text'][:3000]}" if orig else "")
            if self.carry:
                ctx += f"\n[앞에서 한 일의 결과: 메일에 넣을 재료]\n{self.carry[:3000]}"
            ask = (f"너는 메일을 쓰는 사람 본인 '{me}'이다. '{who}'에게 보낼 메일을 1인칭으로 써라. "
                   f"본문에서 '{me} 님'처럼 쓰는 사람 자신을 부르지 마라. 받는 사람을 부를 때는 '{who}님'. "
                   f"정중하고 짧게, 마지막 줄은 '{me} 드림'. "
                   'JSON: {"subject": 제목, "body": 본문}. 받는 사람 주소는 쓰지 마라.\n요청: ' + text)
            for _ in range(2):  # 쓰는 사람을 받는 사람처럼 부르면 한 번 다시 쓴다
                try:
                    d = lang.call(mode="json", text=ask, context=ctx, private=self._mail_private())
                    subject = subject or str(d.get("subject", "")).strip()
                    body = str(d.get("body", "")).strip()
                except Exception as e:
                    log.info("메일 초안 실패: %s", e)
                    break
                if f"{me} 님" not in body and f"{me}님" not in body:
                    break
        if not body:  # 언어 부품이 없으면 정결 님 말에서 본문만 떼어 낸다
            t = re_.sub(r"\d+\s*번\s*(메일|이메일)?\s*(에|에게|으로|로)?", " ", text)
            if True:   # '거기에 ~', '김팀장한테 ~ 보내줘': 받는 곳을 가리키는 앞말은 본문이 아님 (전에는 새 메일 본문에 '김팀장한테'가 들어갔음)
                t = re_.sub(r"^\s*(?:(?:빨리|얼른|지금|바로|자비스|좀|어서)\s+)*((거기|그거|그\s*메일|이\s*메일|방금\s*메일|아까\s*메일|그\s*사람|그분)\s*(에|에게|한테|으로|로)?|\S{1,10}?\s*(님|씨)?\s*(한테|에게|께))\s*", " ", t)
            t = re_.sub(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+\s*(으로|로|에게|한테)?", " ", t)
            t = re_.sub(r"(메일|이메일)\s*(을|를|로)?\s*(좀\s*)?(보내\S*|써\s*줘|작성\S*|써(?=\s|$))", " ", t)
            t = re_.sub(r"^\s*(메일|이메일)\s*(로|으로)\s+", " ", t)   # '김팀장한테 메일로 ~ 라고 보내'의 '메일로'    # '메일 좀 보내줘'도 (전에는 '메일 좀 보내줘'가 제목에 들어갔음)
            t = re_.sub(r"\s*(을|를)?\s*(보내\s*줘|보내줘|보내\s*주세요|전송해\S*|보내)\s*$", " ", t)   # '주소로 회의록 보내줘'의 '보내줘'
            t = re_.sub(r"(메일|이메일)\s*(에|에게)?\s*(?=(답장|회신))", " ", t)   # '메일 답장해 알겠습니다' (전에는 본문이 '메일 알겠습니다')
            t = re_.sub(r"(답장|회신)\s*(해\s*줘|해줘|해|해서|보내\S*)?\s*(줘)?\s*[.,:]?", " ", t)
            body = re_.sub(r"\s+", " ", t).strip(" .,:")
            body = re_.sub(r"\s*(이?라고|하고)\s*(써\s*서|써서|해서)?$", "", body).strip(" .,'\"“”")   # '~ 라고 메일 보내줘'의 '라고'
            if re_.search(r"다고$", body):   # '알겠다고 답장해줘': 옮겨 말한 꼴을 그대로 보내지 않게 자주 쓰는 말만 바꿈
                said = {"알겠다고": "알겠습니다.", "알았다고": "알겠습니다.", "고맙다고": "감사합니다.", "감사하다고": "감사합니다.",
                        "확인했다고": "확인했습니다.", "괜찮다고": "괜찮습니다.", "좋다고": "좋습니다.", "늦는다고": "늦을 것 같습니다.",
                        "늦을 것 같다고": "늦을 것 같습니다.", "참석한다고": "참석하겠습니다.", "못 간다고": "죄송하지만 참석하지 못합니다."}
                key = next((k for k in sorted(said, key=len, reverse=True) if body.endswith(k)), "")
                body = (body[: -len(key)] + said[key]).strip() if key else body[:-1].rstrip() + "."   # 모르는 말은 '~다.'로 (보내기 전에 늘 보여 드림)
            if self.carry and re_.search(r"(그거|그걸|이거|이걸|결과|위\s*내용|그\s*내용|일정|목록)", text):
                body = re_.sub(r"^(그거|그걸|이거|이걸)\s*", "", body).strip()
                body = (body + "\n\n" if body else "") + self.carry[:3000]
        if orig is not None:
            import email.utils as eu

            to = eu.parseaddr(orig.get("reply_to") or orig["from"])[1]
            subject = subject or ("Re: " + orig["subject"] if not orig["subject"].lower().startswith("re:") else orig["subject"])
        # 받는 사람 주소는 정결 님 말이나 기억(정결 님이 알려 준 것)에 있는 것만 쓴다
        if not to:   # 이름을 '~한테/에게/께'로 말했을 때 그 이름이 든 기억에서만 ('메일 초안 써줘'의 '메일' 같은 낱말로 고르지 않음)
            nm = re_.match(r"^\s*(?:(?:빨리|얼른|지금|바로|자비스|좀|어서)\s+)*(\S{1,10}?)\s*(님|씨)?\s*(한테|에게|께)\s", text)   # '빨리 김팀장한테 ~' (전에는 '빨리'를 이름으로 봤음)
            name = nm.group(1) if nm and not re_.fullmatch(r"(거기|그거|그|이|방금|아까|그\s*사람|그분|나|저|내|제)", nm.group(1)) else ""
            for f in (self.memory.facts(name, k=10) if name else []):
                mm = re_.search(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", f)
                if mm and name in f:
                    to = mm.group(0)
                    break
        if not to:
            who = re_.match(r"^\s*(?:(?:빨리|얼른|지금|바로|자비스|좀|어서)\s+)*(\S{1,10}?)\s*(한테|에게|께)\s", text)
            hint = (f" 또는 '{who.group(1)} 메일 주소는 abc@naver.com 이야 기억해'라고 해 두시면 다음부터 이름으로 보낼 수 있어요"
                    " (받은 메일에서 주소를 몰래 가져다 쓰지는 않아요).") if who else ""
            return Outcome(False, "받는 사람 메일 주소를 모르겠어요. 'abc@naver.com 으로 ... 보내줘'처럼 주소를 같이 말해 주세요." + hint)
        if re.search(r"^(no-?reply|noreply|do-?not-?reply|donotreply|mailer-daemon|postmaster|bounce|notifications?)[@.+_-]|^[^@]*(no-?reply|donotreply)[^@]*@", str(to).strip().lower()):
            return Outcome(False, f"{to} 은(는) 답장을 받지 않는 주소예요 (자동 발송용). 보내지 않았어요. 그 회사 고객센터 주소나 앱으로 문의해 주세요.")   # 전에는 그대로 보냈음
        if re.fullmatch(r"(회의록|자료|파일|문서|보고서|사진|첨부\s*파일|첨부|이력서|견적서|계약서)\s*(을|를|좀)?", body.strip()) and not self.carry:
            return Outcome(False, f"'{body.strip()}' 파일을 붙여 보내기는 아직 못 해요. 메일 앱에서 파일을 붙여 보내 주세요. "
                                  "내용만 보내려면 '\"내용\" 이라고 메일 보내줘'처럼 말해 주세요.")
        if not body.strip():
            return Outcome(False, "무슨 내용으로 보낼지 말해 주세요. 예: '알겠다고 답장해줘', '\"내일 뵙겠습니다\" 라고 답장해줘'")
        if not subject:  # 제목이 없으면 본문 첫머리로
            subject = body.splitlines()[0][:30] if body else ""
        acc = (orig or {}).get("account") or a.get("account", "")
        hub_accounts = hub.call(op="accounts")
        acc = acc or (hub_accounts[0]["id"] if hub_accounts else "")
        draft = f"메일을 보낼까요?\n보내는 계정: {acc}\n받는 사람: {to}\n제목: {subject or '(제목 없음)'}\n\n{body}"
        if not self.gate.allow("mail_send", draft):
            return Outcome(False, "알겠어요, 메일은 보내지 않았어요.")
        hub.call(op="send", account=acc, to=to, subject=subject, body=body,
                 in_reply_to=(orig or {}).get("message_id", ""))
        return Outcome(True, f"{to} 에게 메일을 보냈어요. (제목: {subject or '(제목 없음)'})")

    # --- 일정 ------------------------------------------------------------
    def _calendar_remind_before(self, hub, a) -> Outcome:
        """'회의 30분 전에 알려줘': 그 일정 하나만 말한 시간 전에 알림 (모든 일정 15분 전 알림과 따로)."""
        import re as re_
        from datetime import timedelta as td_

        from jarvis.mind.when import day_range, ko_day, parse_when

        src = str(a.get("src") or "")
        n = int(a.get("minutes") or 0)
        if not (0 <= n <= 7 * 24 * 60):
            return Outcome(False, "몇 분 전에 알려 드릴지 말씀해 주세요.")
        sw = parse_when(src)
        if sw.day or sw.range_start:
            start, end = day_range(sw)
        else:
            start, end = _dt_now(), _dt_now() + td_(days=14)
        title = re_.sub(r"\s*(일정|약속|스케줄)\s*(을|를|은|는|이|가)?\s*$", "", self._event_title(src)).strip()
        items = [e for e in hub.call(op="events", start=start, end=end)["items"] if not e.get("all_day") and _dt_iso(e["start"]) > _dt_now()]
        if sw.has_time:
            items = [e for e in items if _dt_iso(e["start"]).strftime("%H:%M") == sw.start.strftime("%H:%M")]
        cands = [e for e in items if title and (title in e["title"] or e["title"] in title)] if title else []
        if not cands:
            return Outcome(False, f"'{title or src}' 일정을 못 찾았어요 (앞으로 2주, 하루 종일 일정은 빼고).")
        if len(cands) > 1:
            cands.sort(key=lambda e: e["start"])
            if len({e["title"] for e in cands}) > 1:
                return Outcome(False, "여러 개가 맞아요. 날짜나 제목을 더 자세히 말해 주세요.\n" + self._events_text(cands, start, end))
            cands = cands[:1]   # 같은 제목이 여러 번이면 가장 가까운 것
        e = cands[0]
        s = _dt_iso(e["start"])
        due = s - td_(minutes=n)
        if due <= _dt_now():
            return Outcome(False, f"'{e['title']}'은(는) {ko_day(s)} {s:%H:%M} 시작이라 그만큼 전은 이미 지났어요.")
        span = f"{n // 60}시간" if n % 60 == 0 else f"{n}분"
        self.memory.add_reminder(due.timestamp(), f"{span} 뒤 '{e['title']}' 시작 ({s:%H:%M})")
        if n == 0:
            return Outcome(True, f"'{e['title']}'이(가) 시작하는 {ko_day(s)} {s:%H:%M}에 알려 드릴게요.")
        return Outcome(True, f"'{e['title']}' ({ko_day(s)} {s:%H:%M}) {span} 전인 {ko_day(due)} {due:%H:%M}에 알려 드릴게요.")

    def _calendar_move(self, hub, a) -> Outcome:
        """'내일 치과 일정 4시로 옮겨줘'. 늘 먼저 묻고 옮김. 길이는 그대로, 날을 말하지 않으면 원래 날 그대로."""
        import re as re_
        from datetime import datetime as dt_, timedelta as td_

        from jarvis.mind.when import day_range, ko_day, parse_when

        src, dst = str(a.get("src") or ""), str(a.get("dst") or "")
        sw = parse_when(src)
        if sw.day or sw.range_start:
            start, end = day_range(sw)
        else:   # 날을 말하지 않았으면 오늘부터 2주 안에서 찾음
            start = _dt_now().replace(hour=0, minute=0, second=0, microsecond=0)
            end = start + td_(days=14)
        title = re_.sub(r"\s*(일정|약속|스케줄)\s*(을|를|은|는)?\s*$", "", self._event_title(src)).strip()
        r = hub.call(op="events", start=start, end=end)
        items = [e for e in r["items"] if not e.get("all_day")]
        if sw.has_time:
            items = [e for e in items if _dt_iso(e["start"]).strftime("%H:%M") == sw.start.strftime("%H:%M")]
        cands = [e for e in items if title and (title in e["title"] or e["title"] in title)] if title else items
        cands = [e for e in cands if e["title"] == title] or cands   # 이름이 꼭 같은 게 있으면 그것만
        if not cands:
            return Outcome(False, f"옮길 일정을 못 찾았어요 ({start:%m-%d}~{(end - td_(days=1)):%m-%d}, '{title or '제목 없음'}'). "
                                  "하루 종일 일정이나 반복 일정은 옮기지 않아요.")
        if len(cands) > 1:
            return Outcome(False, "여러 개가 맞아요. 날짜나 제목을 더 자세히 말해 주세요.\n" + self._events_text(cands, start, end))
        e = cands[0]
        old_s, old_e = _dt_iso(e["start"]), _dt_iso(e["end"])
        tw = parse_when(dst)
        if a.get("delta_min"):   # '1시간 뒤로 미뤄줘'
            new_s = old_s + td_(minutes=int(a["delta_min"]))
        elif not tw.has_time:
            new_s = dt_.combine(tw.day, old_s.time()) if tw.day else None
        elif re_.search(r"(오늘|내일|낼|모레|글피|주|요일|월|\d\s*일)", dst):
            new_s = tw.start
        else:
            new_s = dt_.combine(old_s.date(), tw.start.time())
        if new_s is None:
            return Outcome(False, "몇 시로 옮길지 모르겠어요. '4시로 옮겨줘'처럼 말해 주세요.")
        new_e = new_s + (old_e - old_s)
        detail = (f"일정을 옮길까요? {e['title']} ({e['account']})\n"
                  f"{ko_day(old_s)} {old_s:%H:%M}~{old_e:%H:%M} → {ko_day(new_s)} {new_s:%H:%M}~{new_e:%H:%M}")
        try:
            same = [x for x in hub.call(op="events", start=new_s.replace(hour=0, minute=0), end=new_s.replace(hour=0, minute=0) + td_(days=1))["items"]
                    if x["id"] != e["id"] and not x.get("all_day") and _dt_iso(x["start"]) < new_e and new_s < _dt_iso(x["end"])]
            if same:
                detail += "\n그 시간에 있는 일정: " + ", ".join(f"{_dt_iso(x['start']):%H:%M}~{_dt_iso(x['end']):%H:%M} {x['title']}" for x in same[:3])
        except Exception as ex:
            log.info("겹치는 일정 확인 실패: %s", ex)
        if not self.gate.allow("calendar_move", detail):
            return Outcome(False, "알겠어요, 옮기지 않았어요.")
        try:
            hub.call(op="move", account=e["account"], event_id=e["id"], start=new_s, end=new_e)
        except Exception as ex:
            return Outcome(False, f"옮기지 못했어요: {ex}")
        return Outcome(True, f"'{e['title']}' 일정을 {ko_day(new_s)} {new_s:%H:%M}~{new_e:%H:%M} 로 옮겼어요.")

    def _event_title(self, text: str) -> str:
        import re as re_

        from jarvis.mind.when import DATE_WORDS

        q = re_.search(r"['\"‘“]([^'\"’”]{1,40})['\"’”]", text)
        if q:
            return q.group(1).strip()   # "'분기 보고' 일정 잡아줘": 따옴표 안이 제목 (전에는 따옴표까지 제목)
        text_ = DATE_WORDS.sub(" ", text)   # '3일 뒤 오후 3시에 치과' (전에는 제목이 '뒤 에 치과')
        from jarvis.mind.datecalc import LUNAR, NAMED

        for nm in sorted(list(NAMED) + [k for k in LUNAR if len(k) >= 2], key=len, reverse=True):   # '크리스마스 이브에 파티' -> '파티'
            text_ = re_.sub(re_.escape(nm).replace("\\ ", r"\s*") + r"\s*(날|당일)?\s*(에는|에|엔)?", " ", text_)
        text_ = re_.sub(r"(하루\s*종일|온\s*종일|종일)", " ", text_)
        text_ = re_.sub(r"\d+\s*분\s*(동안|간)", " ", text_)   # '30분 동안 통화'
        text_ = re_.sub(r"(오전|오후|아침|저녁|밤|새벽|낮)\s*(?=\d|(한|두|세|네|다섯|여섯|일곱|여덟|아홉|열한|열두|열)\s*시)", " ", text_)   # '저녁 7시'의 '저녁'만 ('저녁 약속'은 남김)
        text_ = re_.sub(r"\s*[-~]\s*", " ", text_)
        t = re_.sub(r"(오늘|내일|낼|모레|글피|이번\s*주|다음\s*주|담주|\d{1,2}\s*월\s*\d{1,2}\s*일|\d{1,2}\s*일|[월화수목금토일]요일|"
                    r"오전|오후|\d{1,2}\s*시(?!간)\s*(\d{1,2}\s*분|반)?|\d{1,2}:\d{2}|부터|까지|~|\d+\s*시간\s*(동안)?)", " ", text_)
        t = re_.sub(r"(일정|스케줄|(?<!점심 )(?<!저녁 )(?<!아침 )(?<!식사 )(?<!점심)(?<!저녁)약속|캘린더|달력)?\s*(을|를|에|으로|로)?\s*(추가|잡아|넣어|등록|만들어|기록해|적어|취소|지워|삭제|빼|없애)\S*", " ", t)
        t = re_.sub(r"\s+(일정|약속|스케줄)\s*$", "", t) if not re_.search(r"(점심|저녁|아침|술|식사)\s+약속\s*$", t) else t
        t = re_.sub(r"\s*(가야\s*(돼|해|함|한다)|있어|있음|있거든|해야\s*(돼|해)|할\s*거야|예정이야|예정)\s*$", "", t)   # '치과 가야 돼', '회의 있어'
        t = re_.sub(r"\s+", " ", t).strip(" .,에")
        if not t:   # '저녁 7시 저녁 약속 잡아줘': 시간 말을 지우면 남는 게 없음 -> 잡는 말 바로 앞의 '저녁 약속'
            m = list(re_.finditer(r"(?:(점심|저녁|아침|오전|오후)\s+)?(약속|회의|미팅|면접|식사|모임|회식)", text))
            if m:
                t = " ".join(x for x in m[-1].groups() if x)
        return t

    def _events_text(self, items: list[dict], start, end) -> str:
        from datetime import datetime as dt_, timedelta as td_

        from jarvis.mind.when import ko_day

        items = sorted(items, key=lambda e: (str(e.get("start", ""))[:10], not e.get("all_day"), str(e.get("start", ""))))   # 시작 순서 (번호가 시간 순서와 같게)
        self.last_events = items
        span = start.strftime("%m-%d") if (end - start).days <= 1 else f"{start:%m-%d}~{(end - td_(days=1)):%m-%d}"
        if not items:
            return f"{span} 일정이 없어요."
        lines = [f"{span} 일정 {len(items)}개"]
        for i, e in enumerate(items, 1):
            s, en = dt_.fromisoformat(e["start"]), dt_.fromisoformat(e["end"])
            when = ko_day(s) + (" 하루 종일" if e["all_day"] else f" {s:%H:%M}~{en:%H:%M}")
            lines.append(f"{i}. {when} {e['title']}" + (f" @{e['location']}" if e.get("location") else "") + f" ({e['account']})")
        return "\n".join(lines)

    def _do_calendar(self, a, u, text) -> Outcome:
        from jarvis.mind.understand import calendar_args
        from jarvis.mind.when import day_range, parse_when

        hub = self._part(Kind.CALENDAR)
        if hub is None:
            return Outcome(False, "연결된 캘린더가 없어요. `연결.bat`(jarvis 연결)에서 캘린더를 추가해 주세요.")
        if not a.get("op"):
            a = {**calendar_args(text), **a}
        ref = re.compile(r"(그|방금|아까)\s*(잡은|넣은|추가한|만든)?\s*(회의|일정|약속|미팅)")
        le = getattr(self, "last_event", None)
        if le and a.get("op") in ("move", "delete") and ref.search(text):   # '그 회의 11시로 바꿔줘': 방금 넣은 일정
            day = f"{le['start'].month}월 {le['start'].day}일 {le['title']} "   # 그 일정의 날짜도 같이 (다른 날 같은 이름 일정과 헷갈리지 않게)
            text = ref.sub(day, text, 1)
            a = {**a, **{k: ref.sub(day, str(a[k]), 1) for k in ("src", "text") if a.get(k)}}
        if a.get("op") == "list" and a.get("text"):   # '일정 다 보여줘' -> '이번 주 일정', '31일에 뭐 있어' -> '31일 일정'
            text = str(a["text"])
        w = parse_when(text)
        if w.unknown_name and not (w.day or w.range_start):
            return Outcome(False, f"'{w.unknown_name}'은 음력 날이라 날짜를 셀 꾸러미(korean-lunar-calendar)가 있어야 해요. 날짜로 말해 주세요 (예: 2월 7일 일정).")
        if a["op"] == "after_events":
            from datetime import datetime as dt_, timedelta as td_

            from jarvis.mind.understand import rule_understand as ru_

            cmd = str(a.get("cmd", ""))
            u2 = ru_(cmd)
            if u2["intent"] != "home" or u2["args"].get("op") != "act":
                return Outcome(False, "일정이 끝난 뒤에 할 수 있는 건 지금은 집 기기 켜고 끄기만이에요. 예: '오늘 일정 끝나면 불 꺼줘'")
            d0 = _dt_now().replace(hour=0, minute=0, second=0, microsecond=0)
            items = [e for e in hub.call(op="events", start=d0, end=d0 + td_(days=1))["items"]
                     if not e.get("all_day") and (not a.get("word") or a["word"] in e["title"])]
            if not items:
                return Outcome(False, "오늘 남은 일정이 없어서 언제 할지 모르겠어요.")
            last = max(items, key=lambda e: _dt_iso(e["end"]))
            end = _dt_iso(last["end"])
            if end <= _dt_now():
                return Outcome(False, f"오늘 마지막 일정('{last['title']}')은 {end:%H:%M}에 이미 끝났어요.")
            return self._do_home({**u2["args"], "command": cmd, "at_ts": end.timestamp()}, u2, cmd)
        if a["op"] == "busy_days":   # '이번 주 바쁜 날 언제야': 날마다 일정 시간을 더해 봄 (하루 종일 일정은 개수만)
            from datetime import timedelta as td_

            from jarvis.mind.when import ko_day

            start, end = day_range(w)
            r = hub.call(op="events", start=start, end=end)
            days = {}
            d = start
            while d < end:
                days[d.date()] = [0, 0]
                d += td_(days=1)
            for e in r["items"]:
                k = _dt_iso(e["start"]).date()
                if k in days:
                    days[k][0] += 1
                    if not e.get("all_day"):
                        days[k][1] += int((_dt_iso(e["end"]) - _dt_iso(e["start"])).total_seconds() // 60)
            if not any(v[0] for v in days.values()):
                return Outcome(True, f"{start:%m-%d}~{(end - td_(days=1)):%m-%d}엔 일정이 없어요. 다 한가해요.")
            order = sorted(days.items(), key=lambda kv: (kv[1][1], kv[1][0]), reverse=not a.get("free"))
            pick = order[:2]
            lines = [f"- {ko_day(_dt_now().replace(year=k.year, month=k.month, day=k.day))}: 일정 {v[0]}개, {v[1] // 60}시간 {v[1] % 60}분" for k, v in pick]
            return Outcome(True, ("제일 한가한 날" if a.get("free") else "제일 바쁜 날") + "\n" + "\n".join(lines))
        if a["op"] == "conflicts":
            from datetime import timedelta as td_

            start, end = day_range(w) if (w.day or w.range_start) else (_dt_now().replace(hour=0, minute=0, second=0, microsecond=0),
                                                                        _dt_now().replace(hour=0, minute=0, second=0, microsecond=0) + td_(days=7))
            r = hub.call(op="events", start=start, end=end)
            pairs = overlaps(r["items"])
            span = f"{start:%m-%d}~{(end - td_(days=1)):%m-%d}"
            if not pairs:
                return Outcome(True, f"{span} 겹치는 일정이 없어요." + (("\n(못 읽은 캘린더: " + "; ".join(r["errors"]) + ")") if r["errors"] else ""))
            from jarvis.mind.when import ko_day

            lines = [f"{span} 겹치는 일정 {len(pairs)}쌍:"]
            for x, y in pairs[:8]:
                xs, ys = _dt_iso(x["start"]), _dt_iso(y["start"])
                lines.append(f"- {ko_day(xs)} {xs:%H:%M}~{_dt_iso(x['end']):%H:%M} {x['title']} ↔ {ys:%H:%M}~{_dt_iso(y['end']):%H:%M} {y['title']}")
            return Outcome(True, "\n".join(lines))
        if a["op"] == "at":   # '3시에 뭐 있어', '내일 오후 2시에 약속 있어?': 그 시각에 걸쳐 있거나 그 시간 안에 시작하는 일정
            from datetime import timedelta as td_

            from jarvis.mind.when import ko_day

            d0 = _dt_now().replace(hour=0, minute=0, second=0, microsecond=0) + td_(days=int(a.get("day", 0)))
            h, mi, part = int(a.get("hour", 0)), int(a.get("minute", 0)), str(a.get("part", ""))
            if part in ("오후", "저녁", "밤", "낮"):
                hours = [h if h >= 12 else h + 12]
            elif part in ("오전", "아침", "새벽"):
                hours = [h % 12]
            else:
                hours = [h] if h >= 12 or h == 0 else [h, h + 12]   # '3시': 새벽 3시와 오후 3시 둘 다 봄
            r = hub.call(op="events", start=d0, end=d0 + td_(days=1))
            hits, seen = [], set()
            for hh in hours:
                t0 = d0 + td_(hours=hh, minutes=mi)
                for e in r["items"]:
                    if e.get("all_day") or e.get("id") in seen or (a.get("word") and a["word"] not in str(e.get("title", ""))):
                        continue
                    s_, e_ = _dt_iso(e["start"]), _dt_iso(e["end"])
                    if s_ <= t0 < e_ or t0 <= s_ < t0 + td_(hours=1):
                        seen.add(e.get("id"))
                        hits.append(e)
            err = ("\n(못 읽은 캘린더: " + "; ".join(r["errors"]) + ")") if r["errors"] else ""
            when = " 또는 ".join(f"{hh:02d}:{mi:02d}" for hh in hours)
            if not hits:
                return Outcome(not r["errors"], f"{ko_day(d0)} {when}에는 {repr(a['word']) + ' 들어간 ' if a.get('word') else ''}일정이 없어요." + err)
            hits.sort(key=lambda e: e["start"])
            lines = [f"- {_dt_iso(e['start']):%H:%M}~{_dt_iso(e['end']):%H:%M} {e['title']}" + (f" ({e['location']})" if e.get("location") else "")
                     + (" (이미 끝났어요)" if _dt_iso(e["end"]) <= _dt_now() else "") for e in hits]
            return Outcome(True, f"{ko_day(d0)} {when} 무렵 일정:\n" + "\n".join(lines) + err)
        if a["op"] == "find":   # '다음 치과 언제야': 제목에 그 말이 든 가장 가까운 일정 (말한 날이 있으면 그 안에서)
            from datetime import datetime as dt_, timedelta as td_

            from jarvis.mind.when import ko_day

            word = str(a.get("word") or "").strip()
            now = dt_.now()
            if w.day or w.range_start:
                start, end = day_range(w)
                span = "말씀하신 기간"
            else:
                start, end = now.replace(hour=0, minute=0, second=0, microsecond=0), now + td_(days=180)   # 오늘 이미 지난 일정도 (전에는 '치과 몇 시야'가 오늘 지난 치과를 못 찾았음)
                span = "오늘부터 180일"
            r = hub.call(op="events", start=start, end=end)
            items = sorted((e for e in r["items"] if word and word.replace(" ", "") in str(e["title"]).replace(" ", "")), key=lambda e: e["start"])
            items = [e for e in items if _dt_iso(e["end"]) > now] or items
            err = ("\n(못 읽은 캘린더: " + "; ".join(r["errors"]) + ")") if r["errors"] else ""
            if not items:
                return Outcome(not r["errors"], f"{span} 안에 '{word}' 들어간 일정이 없어요." + err)
            e = items[0]
            if a.get("after"):   # '회의 끝나고 뭐 있어': 그 일정이 끝난 뒤 같은 날 첫 일정
                fe = _dt_iso(e["end"])
                day_end = fe.replace(hour=0, minute=0, second=0, microsecond=0) + td_(days=1)
                nxt = sorted((x for x in hub.call(op="events", start=fe, end=day_end)["items"]
                              if x.get("id") != e.get("id") and not x.get("all_day") and _dt_iso(x["start"]) >= fe), key=lambda x: x["start"])
                if not nxt:
                    return Outcome(True, f"'{e['title']}'({ko_day(fe)} {fe:%H:%M} 끝) 뒤로는 그날 일정이 없어요." + err)
                n0 = _dt_iso(nxt[0]["start"])
                _last = (f" @{nxt[0]['location']}" if nxt[0].get("location") else nxt[0]["title"])[-1:]
                _c = ord(_last) - 0xAC00 if _last else -1
                _cop = "이에요" if (0 <= _c < 11172 and _c % 28) or (_last and not ("가" <= _last <= "힣")) else "예요"   # '치과예요', '회의예요', '점심이에요'
                return Outcome(True, f"'{e['title']}'({fe:%H:%M} 끝) 다음은 {n0:%H:%M} {nxt[0]['title']}"
                               + (f" @{nxt[0]['location']}" if nxt[0].get("location") else "") + f"{_cop} ({int((n0 - fe).total_seconds() // 60)}분 뒤)." + err)
            s = _dt_iso(e["start"])
            when = ko_day(s) + (" 하루 종일" if e.get("all_day") else f" {s:%H:%M}")
            more = f" (그 뒤로 {len(items) - 1}개 더 있어요)" if len(items) > 1 else ""
            if a.get("remain"):   # '다음 회의까지 얼마나 남았어'
                mins = int((s - now).total_seconds() // 60)
                left = "지금 진행 중이에요" if mins < 0 else (f"{mins}분 남았어요" if mins < 120 else (f"{mins // 60}시간 {mins % 60}분 남았어요" if mins < 2880 else f"{mins // 1440}일 남았어요"))
                return Outcome(True, f"'{word}' 일정까지 {left}: {when} {e['title']}" + (f" @{e['location']}" if e.get("location") else "") + err)
            nowhere = " (장소는 일정에 적혀 있지 않아요)" if not e.get("location") and re.search(r"(어디|장소|위치)", text) else ""   # '회의 장소 어디야'
            return Outcome(True, f"'{word}' 일정: {when} {e['title']}" + (f" @{e['location']}" if e.get("location") else "") + nowhere + more + err)
        if a["op"] == "next":
            from datetime import datetime as dt_, timedelta as td_

            from jarvis.mind.when import ko_day

            now = dt_.now()
            r = hub.call(op="events", start=now, end=now + td_(days=60))
            items = sorted(r["items"], key=lambda e: e["start"])
            if not items:
                return Outcome(not r["errors"], "앞으로 60일 안에 일정이 없어요." + (("\n(못 읽은 캘린더: " + "; ".join(r["errors"]) + ")") if r["errors"] else ""))
            e = items[0]
            s = dt_.fromisoformat(e["start"]).replace(tzinfo=None)
            mins = int((s - now).total_seconds() // 60)
            left = "지금 진행 중" if mins < 0 else (f"{mins}분 뒤" if mins < 120 else (f"{mins // 60}시간 뒤" if mins < 2880 else f"{mins // 1440}일 뒤"))
            when = ko_day(s) + (" 하루 종일" if e.get("all_day") else f" {s:%H:%M}")
            return Outcome(True, f"다음 일정: {when} {e['title']}" + (f" @{e['location']}" if e.get("location") else "") + f" ({left})")
        if a["op"] == "count":
            from jarvis.mind.when import ko_day

            start, end = day_range(w)
            r = hub.call(op="events", start=start, end=end)
            word = str(a.get("word") or "")
            items = [e for e in r["items"] if not word or word in e["title"]]
            from datetime import timedelta as td_

            span = ko_day(start) if (end - start).days <= 1 else f"{ko_day(start)}~{ko_day(end - td_(days=1))}"
            err = ("\n(못 읽은 캘린더: " + "; ".join(r["errors"]) + ")") if r["errors"] else ""
            head = f"{span} " + (f"'{word}' 들어간 " if word else "") + f"일정 {len(items)}개예요."
            return Outcome(not (r["errors"] and not r["items"]), head + ("\n" + self._events_text(items, start, end) if items else "") + err)
        if a["op"] == "hours":   # '이번 주 일정 몇 시간이야': 하루 종일 일정은 빼고 시간만 합침 (겹치는 시간은 한 번만)
            start, end = day_range(w)
            r = hub.call(op="events", start=start, end=end)
            spans = sorted((max(_dt_iso(e["start"]), start), min(_dt_iso(e["end"]), end)) for e in r["items"] if not e.get("all_day"))
            total, cur_s, cur_e = 0.0, None, None
            for s0, e0 in spans:
                if cur_e is None or s0 > cur_e:
                    if cur_e is not None:
                        total += (cur_e - cur_s).total_seconds()
                    cur_s, cur_e = s0, e0
                else:
                    cur_e = max(cur_e, e0)
            if cur_e is not None:
                total += (cur_e - cur_s).total_seconds()
            allday = sum(1 for e in r["items"] if e.get("all_day"))
            from datetime import timedelta as td_

            span = f"{start:%m-%d}" + (f"~{(end - td_(days=1)):%m-%d}" if (end - start).days > 1 else "")
            err = ("\n(못 읽은 캘린더: " + "; ".join(r["errors"]) + ")") if r["errors"] else ""
            h, mnt = int(total // 3600), int(total % 3600 // 60)
            return Outcome(True, f"{span} 일정 {len(spans)}개, 합쳐서 {h}시간 {mnt}분이에요 (겹치는 시간은 한 번만 셈)"
                           + (f". 하루 종일 일정 {allday}개는 뺐어요." if allday else ".") + err)
        if a["op"] == "now":   # '지금 진행 중인 일정 뭐야': 지금 시각에 걸친 것만
            from datetime import datetime as dt_, timedelta as td_

            now = dt_.now()
            day0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
            r = hub.call(op="events", start=day0, end=day0 + td_(days=1))
            cur = [e for e in r["items"] if not e.get("all_day") and _dt_iso(e["start"]) <= now < _dt_iso(e["end"])]
            err = ("\n(못 읽은 캘린더: " + "; ".join(r["errors"]) + ")") if r["errors"] else ""
            if not cur:
                return Outcome(not r["errors"], "지금 진행 중인 일정은 없어요." + err)
            lines = [f"지금 진행 중인 일정 {len(cur)}개:"] + [f"- {_dt_iso(e['start']):%H:%M}~{_dt_iso(e['end']):%H:%M} {e['title']} "
                                                       f"(끝나기까지 {max(1, int((_dt_iso(e['end']) - now).total_seconds() // 60))}분)" for e in cur]
            return Outcome(True, "\n".join(lines) + err)
        if a["op"] == "list":
            start, end = day_range(w)
            if a.get("after_now"):   # '오늘 남은 일정': 지금 이후 (진행 중인 것 포함)
                from datetime import datetime as dt_

                start = max(start, dt_.now().replace(second=0, microsecond=0))
            r = hub.call(op="events", start=start, end=end)
            part = next(((k, h0, h1) for k, h0, h1 in (("오전", 0, 12), ("아침", 5, 12), ("오후", 12, 18), ("낮", 11, 17), ("저녁", 17, 22), ("밤", 19, 24))
                         if k in text), None)
            if part and not a.get("after_now"):   # '내일 오후 일정', '오늘 저녁에 뭐 있어': 그때 시작하는 것만
                r = {**r, "items": [e for e in r["items"] if not e.get("all_day") and part[1] <= _dt_iso(e["start"]).hour < part[2]]}
                if not r["items"] and not r["errors"]:
                    return Outcome(True, f"{start:%m-%d} {part[0]}에는 일정이 없어요.")
            if a.get("after_now"):
                from datetime import datetime as dt_

                now = dt_.now()
                r = {**r, "items": [e for e in r["items"] if _dt_iso(e["end"]) > now]}
                if not r["items"] and not r["errors"]:
                    return Outcome(True, "남은 일정이 없어요.")
            if a.get("word"):   # '내일 일정 중에 회의만 보여줘'
                r = {**r, "items": [e for e in r["items"] if a["word"] in e["title"]]}
                if not r["items"] and not r["errors"]:
                    return Outcome(True, f"{start:%m-%d}에 '{a['word']}'이(가) 들어간 일정이 없어요.")
            err = ("\n(못 읽은 캘린더: " + "; ".join(r["errors"]) + ")") if r["errors"] else ""
            return Outcome(not (r["errors"] and not r["items"]), self._events_text(r["items"], start, end) + err)
        if a["op"] == "add":
            if not w.has_time and not w.day:
                return Outcome(False, "언제인지 모르겠어요. '내일 오후 3시 치과 일정 추가해줘'처럼 말해 주세요.")
            from datetime import datetime as dt_, time as tm_, timedelta as td_

            title = a.get("title") or self._event_title(text) or "일정"
            start = w.start or dt_.combine(w.day, tm_(9, 0))
            end = w.end or start + td_(hours=1)
            if not w.has_time and w.day and re.search(r"(하루\s*종일|온\s*종일|종일|하루\s*내내)", text):   # '1월 5일 하루 종일 휴가 일정 추가' (전에는 9시~10시)
                start, end = dt_.combine(w.day, tm_(0, 0)), dt_.combine(w.day, tm_(23, 59))
            detail = f"일정 추가: {start:%m-%d %H:%M}~{end:%H:%M} {title}"
            same = []
            try:   # 같은 시간에 있는 일정을 같이 알림 (넣을지는 정결 님이 정함)
                day0 = start.replace(hour=0, minute=0, second=0, microsecond=0)
                same = [e for e in hub.call(op="events", start=day0, end=day0 + td_(days=1))["items"]
                        if not e.get("all_day") and _dt_iso(e["start"]) < end and start < _dt_iso(e["end"])]
                if same:
                    detail += "\n같은 시간에 있는 일정: " + ", ".join(f"{_dt_iso(e['start']):%H:%M}~{_dt_iso(e['end']):%H:%M} {e['title']}" for e in same[:3])
            except Exception as e:
                log.info("겹치는 일정 확인 실패: %s", e)
            # 평소엔 넣고 알리기만, 같은 시간에 다른 일정이 있으면 먼저 묻기
            if not self.gate.allow("calendar_add_overlap" if same else "calendar_add", detail):
                return Outcome(False, "알겠어요, 일정은 넣지 않았어요.")
            ev = hub.call(op="add", title=title, start=start, end=end, account=a.get("account", ""))
            from jarvis.mind.when import ko_day

            acc = ev.get("account", "캘린더") if isinstance(ev, dict) else "캘린더"
            self.last_event = {"title": title, "start": start}
            return Outcome(True, f"{acc}에 일정을 넣었어요: {ko_day(start)} {start:%H:%M}~{end:%H:%M} {title}")
        if a["op"] == "move":
            return self._calendar_move(hub, a)
        if a["op"] == "remind_before":
            return self._calendar_remind_before(hub, a)
        if a["op"] in ("first", "last"):
            from jarvis.mind.when import ko_day

            start, end = day_range(w)
            r = hub.call(op="events", start=start, end=end)
            items = [e for e in r["items"] if not e.get("all_day")]
            err = ("\n(못 읽은 캘린더: " + "; ".join(r["errors"]) + ")") if r["errors"] else ""
            if not items:
                allday = [e["title"] for e in r["items"] if e.get("all_day")]
                return Outcome(not r["errors"], f"{ko_day(start)}엔 시간이 정해진 일정이 없어요." + (f" (하루 종일: {', '.join(allday)})" if allday else "") + err)
            if a["op"] == "first":
                e = min(items, key=lambda x: _dt_iso(x["start"]))
                s = _dt_iso(e["start"])
                return Outcome(True, f"{ko_day(start)} 첫 일정은 {s:%H:%M} {e['title']}이에요" + (f" @{e['location']}" if e.get("location") else "") + f" (그날 일정 {len(items)}개)." + err)
            e = max(items, key=lambda x: _dt_iso(x["end"]))
            f = _dt_iso(e["end"])
            return Outcome(True, f"{ko_day(start)} 일정은 {f:%H:%M}에 끝나요 (마지막: {_dt_iso(e['start']):%H:%M}~{f:%H:%M} {e['title']})." + err)
        if a["op"] == "delete" and re.search(r"(일정|약속|스케줄)\s*(을|를)?\s*(다|전부|모두|싹)\s*(취소|지워|삭제|없애|빼)", text):
            start, end = day_range(w)   # '내일 일정 다 취소해줘': 그날 것을 한 번에 묻고 지움
            if not (w.day or w.range_start):
                return Outcome(False, "어느 날 일정을 다 지울지 말씀해 주세요. 예: '내일 일정 다 취소해줘'")
            r = hub.call(op="events", start=start, end=end)
            items = r["items"]
            if not items:
                return Outcome(False, f"{start:%m-%d}엔 지울 일정이 없어요.")
            if not self.gate.allow("calendar_delete_many", f"일정 {len(items)}개를 지울까요?\n" + self._events_text(items, start, end)):
                return Outcome(False, "알겠어요, 하나도 지우지 않았어요.")
            gone, bad = [], []
            for e in items:
                try:
                    hub.call(op="delete", account=e["account"], event_id=e["id"])
                    gone.append(e["title"])
                except Exception as ex:
                    bad.append(f"{e['title']}({ex})")
            return Outcome(not bad, f"{len(gone)}개 지웠어요: {', '.join(gone)}" + (f"\n못 지운 것: {', '.join(bad)}" if bad else ""))
        if a["op"] == "delete":
            start, end = day_range(w)
            if not (w.day or w.range_start):   # '치과 일정 취소해줘': 날짜를 안 말하면 오늘부터 30일 안에서 찾음
                from datetime import timedelta as td_

                end = start + td_(days=30)
            title = self._event_title(text)
            r = hub.call(op="events", start=start, end=end)
            cands = [e for e in r["items"] if title and (title in e["title"] or e["title"] in title)] or (r["items"] if not title else [])
            if not cands and title and re.search(r"(랑|이랑|하고|,)\s", title + " "):
                cands = r["items"]   # '치과랑 팀 회의 취소해': 아래에서 이름마다 하나씩 고름
            if len(cands) > 1 and w.start is not None:   # '내일 3시 일정 취소해': 그 시각에 시작하는 것만 (전에는 '여러 개가 맞아요')
                at = [e for e in cands if _dt_iso(e["start"]).strftime("%H:%M") == w.start.strftime("%H:%M")]
                cands = at or cands
            if len(cands) > 1 and title:   # '회의 취소': '회의'와 '팀 회의'가 다 있으면 이름이 딱 맞는 것 하나만 (지우기 전에 묻는 건 같음)
                exact = [e for e in cands if e["title"] == title]
                cands = exact if len(exact) == 1 else cands
            parts = [p.strip() for p in re.split(r"(?:이랑|랑|하고)\s+|\s*,\s*", title) if p.strip()] if title else []   # '와·과'는 '치과'에도 있어서 안 씀
            if len(parts) >= 2:   # '치과랑 팀 회의 취소해': 이름마다 딱 하나씩 맞으면 한 번에 묻고 지움 (하나라도 못 찾으면 하나도 안 지움)
                picks = []
                for p in parts:
                    hit = [e for e in r["items"] if p in e["title"] or e["title"] in p]
                    hit = [e for e in hit if e["title"] == p] or hit   # '팀 회의2'는 '팀 회의'보다 딱 맞는 것
                    if not hit:
                        return Outcome(False, f"'{p}' 일정을 못 찾아서 아무것도 지우지 않았어요.")   # 전에는 찾은 것만 지웠음
                    if len(hit) > 1:
                        return Outcome(False, f"'{p}'에 맞는 일정이 여러 개예요. 아무것도 지우지 않았어요. 더 자세히 말해 주세요.\n" + self._events_text(hit, start, end))
                    picks.append(hit[0])
                if picks and len({e["id"] for e in picks}) == len(picks):
                    shown = "\n".join(f"- {e['start'][5:16].replace('T', ' ')} {e['title']} ({e['account']})" for e in picks)
                    if not self.gate.allow("calendar_delete", f"일정 {len(picks)}개를 지울까요?\n{shown}"):
                        return Outcome(False, "알겠어요, 지우지 않았어요.")
                    gone, fail = [], []
                    for e in picks:
                        rr_ = hub.call(op="delete", account=e["account"], event_id=e["id"])
                        (fail if rr_ is False or (isinstance(rr_, dict) and rr_.get("ok") is False) else gone).append(e["title"])
                    if fail:   # 캘린더가 지웠다고 하지 않으면 지웠다고 말하지 않음
                        return Outcome(bool(gone), (f"일정 {len(gone)}개를 지웠어요: {', '.join(gone)}. " if gone else "") + f"{', '.join(fail)}은(는) 캘린더가 지우지 못했어요.")
                    return Outcome(True, f"일정 {len(gone)}개를 지웠어요: {', '.join(gone)}")
            if not cands:
                return Outcome(False, f"{start:%m-%d}" + (f"~{end:%m-%d}" if (end - start).days > 1 else "") + f"에 '{title}' 일정을 못 찾았어요.")
            if len(cands) > 1:
                return Outcome(False, "여러 개가 맞아요. 더 자세히 말해 주세요.\n" + self._events_text(cands, start, end))
            e = cands[0]
            if not self.gate.allow("calendar_delete", f"일정을 지울까요? {e['start'][5:16].replace('T', ' ')} {e['title']} ({e['account']})"):
                return Outcome(False, "알겠어요, 지우지 않았어요.")
            rr_ = hub.call(op="delete", account=e["account"], event_id=e["id"])
            if rr_ is False or (isinstance(rr_, dict) and rr_.get("ok") is False):   # 캘린더가 지웠다고 하지 않으면 지웠다고 말하지 않음
                return Outcome(False, f"'{e['title']}' 일정을 캘린더가 지우지 못했어요. 캘린더 앱에서 확인해 주세요.")
            return Outcome(True, f"'{e['title']}' 일정을 지웠어요.")
        return Outcome(False, "일정으로 무엇을 할지 모르겠어요.")

    # --- 스마트홈 ----------------------------------------------------------
    def _home_for(self, said: str):
        if not said or self.reg is None:
            return None
        try:
            hub = self.reg.get(Kind.HOME)
        except Exception:
            return None
        try:
            found, _ = hub.find(said)
        except Exception:
            return None
        return found[0] if len(found) == 1 else None

    _ON_STATES = {"on", "open", "opening", "unlocked", "heat", "cool", "heat_cool", "auto", "dry", "fan_only", "playing"}

    def _home_history(self, hub, a) -> Outcome:
        """'거실 불 언제 켰어?', '에어컨 몇 시간 켜져 있었어?': 지난 24시간 상태 기록 (홈어시스턴트만). 보기만."""
        from dataclasses import asdict
        from datetime import datetime as dt_, timezone as tz_

        found, errors = hub.find(a.get("device", ""))
        if not found:
            return Outcome(False, f"'{a.get('device', '')}' 기기를 못 찾았어요.")
        if len(found) > 1:
            return Outcome(False, "어느 기기인지 골라 주세요: " + ", ".join(d.name for d in found))
        d = found[0]
        try:
            rows = hub.call(op="history", device=asdict(d), hours=24)
        except NotImplementedError as e:
            return Outcome(False, str(e))
        except Exception as e:
            return Outcome(False, f"기록을 못 받았어요: {e}")
        def at(s):
            return dt_.fromisoformat(s.replace("Z", "+00:00")).astimezone().replace(tzinfo=None)
        rows = [(st.lower(), at(t)) for st, t in rows if t]
        if not rows:
            return Outcome(True, f"{d.name}: 지난 24시간 기록이 없어요.")
        now = dt_.now()
        on = self._ON_STATES
        if a.get("ask") == "duration":
            from datetime import timedelta as td_

            begin = now - td_(hours=24)   # 첫 줄의 바뀐 때가 24시간보다 앞일 수 있어서 자름
            total = 0.0
            for i, (st, t0) in enumerate(rows):
                t1 = rows[i + 1][1] if i + 1 < len(rows) else now
                if st in on:
                    total += max(0.0, (t1 - max(t0, begin)).total_seconds())
            h, m = int(total // 3600), int(total % 3600 // 60)
            return Outcome(True, f"{d.name}: 지난 24시간 동안 켜져(열려) 있던 시간은 {h}시간 {m}분이에요." + (" 지금도 켜져 있어요." if rows[-1][0] in on else ""))
        want_on = a.get("ask") != "off"
        # 첫 줄은 기록 시작 때의 상태라서 '바뀐 때'가 아님 → 둘째 줄부터 봄
        hits = [t for (st, t), (pst, _) in zip(rows[1:], rows[:-1]) if (st in on) == want_on and (pst in on) != want_on]
        word = "켜진(열린)" if want_on else "꺼진(닫힌)"
        if not hits:
            now_word = "켜져" if rows[-1][0] in on else "꺼져"
            return Outcome(True, f"{d.name}: 지난 24시간 안에 {word} 기록이 없어요. 지금은 {now_word} 있어요.")
        from jarvis.mind.when import ko_day

        t = hits[-1]
        return Outcome(True, f"{d.name}: 마지막으로 {word} 때는 {ko_day(t)} {t:%H:%M}이에요" + (f" (24시간 안에 {len(hits)}번)" if len(hits) > 1 else "") + ".")

    def _home_later(self, a, found) -> Outcome:
        """'30분 뒤에 거실 불 꺼줘': 한 번짜리 예약. 그 시각에 같은 말을 자비스가 다시 처리해서 같은 안전 장치를 거침
        (문 잠금 같은 위험한 기기는 그때 물어봄)."""
        from datetime import datetime as dt_

        if "at_ts" in a:   # '10시에 꺼줘': 말한 시각 (오전·오후를 안 말하면 가장 가까운 때)
            due = float(a["at_ts"])
            if not (30 <= due - time.time() <= 48 * 3600):
                return Outcome(False, "그 시각은 이미 지났거나 너무 멀어요. 지금부터 48시간 안의 시각으로 말씀해 주세요 (바로 하지 않았어요).")
        else:
            n = int(a["delay_min"])
            if not (1 <= n <= 24 * 60):
                return Outcome(False, "1분에서 24시간 사이로 말씀해 주세요.")
            due = time.time() + n * 60
        cmd = re.sub(r"\s+", " ", str(a.get("command") or "")).strip()
        names = ", ".join(d.name for d in found[:3])
        if not self.gate.allow("home_schedule", f"{dt_.fromtimestamp(due):%H:%M}에 '{cmd}' 하기 예약 ({names})"):
            return Outcome(False, "알겠어요, 예약하지 않았어요.")
        sid = self.memory.add_schedule("task", cmd, f"once:{int(due)}", due)
        risky = any(d.risky for d in found)
        from jarvis.mind.when import ko_day

        when = f"{ko_day(dt_.fromtimestamp(due))} {dt_.fromtimestamp(due):%H:%M}" if "at_ts" in a else f"{dt_.fromtimestamp(due):%H:%M}"
        return Outcome(True, f"{when}에 '{cmd}' 할게요 ({names}). 예약 {sid}번, 취소는 /예약취소 {sid}."
                       + (" 위험할 수 있는 기기라 그때 한 번 더 여쭤볼게요." if risky else ""))

    def _do_home(self, a, u, text) -> Outcome:
        global _MODE_KO
        _MODE_KO = {"cool": "냉방", "heat": "난방", "dry": "제습", "fan_only": "송풍", "auto": "자동", "heat_cool": "냉난방 자동", "off": "끄기"}
        from dataclasses import asdict
        from jarvis.mind.understand import home_args

        lt_ = getattr(self, "_last_timer", None)
        if a.get("op") == "undo" and not a.get("expect") and not a.get("device") and self.last_action_name == "timer" and lt_ and time.time() - lt_[1] <= 1800:
            if self.memory.cancel_reminder(int(lt_[0])):   # '방금 거 취소': 바로 앞에 맞춘 타이머 (전에는 앞 창에 Ctrl+Z 를 눌렀음)
                self._last_timer = None
                return Outcome(True, f"방금 맞춘 {lt_[2]}를 껐어요.")
            return Outcome(False, f"방금 맞춘 {lt_[2]}는 이미 울렸거나 꺼져 있어요.")
        hub = self._part(Kind.HOME)
        if hub is None and a.get("op") == "undo" and not a.get("device"):
            return Outcome(False, "되돌릴 게 없어요. 되돌리기는 자비스가 방금 맞춘 타이머나 30분 안에 켜거나 끈 집 기기 하나만 할 수 있어요. "
                                  "앞 창에서 방금 한 걸 되돌리려면 '실행 취소'라고 해 주세요 (Ctrl+Z).")
        if hub is None:
            return Outcome(False, "연결된 스마트홈이 없어요. `연결.bat`(jarvis 연결)에서 Home Assistant, SmartThings, 휴, 투야 중 하나를 추가해 주세요.")
        if not a.get("op"):
            a = {**(home_args(text) or {"op": "list"}), **a}
        if a["op"] == "undo":
            return self._home_undo(hub, a)
        if a["op"] == "hint":   # 바꾸지 않고 말만 ('에어컨 너무 추워', '에어컨 바람 세게')
            return Outcome(False, str(a.get("say") or "아무것도 바꾸지 않았어요."))
        if a["op"] == "all_off":   # '집에 켜진 거 다 꺼': 켜진 기기를 보여 주고 먼저 물은 뒤 하나씩 끔 (위험한 기기는 그 기기대로 또 물음)
            r = hub.call(op="devices")
            on = [d for d in r.get("items", []) if str(d.get("state", "")).lower() in ("on", "cool", "heat", "dry", "fan_only", "auto", "heat_cool")
                  and d.get("kind") not in ("lock", "cover", "door", "garage", "valve", "camera", "alarm", "vacuum")]
            if not on:
                return Outcome(True, "켜진 기기가 없어요.")
            names = ", ".join(d["name"] for d in on[:10])
            if not self.gate.allow("home_all_off", f"켜진 기기 {len(on)}개를 모두 끌까요? {names}"):
                return Outcome(False, "알겠어요, 그대로 뒀어요.")
            outs = []
            for d in on:
                o = self._do_home({"op": "act", "device": d["name"], "action": "off", "value": None}, u, f"{d['name']} 꺼줘")
                outs.append(o.text)
            return Outcome(True, "\n".join(outs))
        if a["op"] == "state":   # '거실 불 켜져 있어?': 보기만 (켜거나 끄지 않음)
            found, errors = hub.find(a.get("device", ""))
            if not found:
                return Outcome(False, f"'{a.get('device', '')}' 기기를 못 찾았어요. '집 기기 목록 보여줘'로 이름을 확인해 주세요."
                               + ("\n" + "; ".join(errors) if errors else ""))
            ko = {"on": "켜짐", "off": "꺼짐", "locked": "잠김", "unlocked": "잠금 풀림", "open": "열림", "closed": "닫힘",
                  "opening": "열리는 중", "closing": "닫히는 중", "unavailable": "연결 안 됨",
                  "cool": "켜짐 (냉방)", "heat": "켜짐 (난방)", "dry": "켜짐 (제습)", "fan_only": "켜짐 (송풍)", "auto": "켜짐 (자동)",
                  "heat_cool": "켜짐 (냉난방 자동)",   # 홈어시스턴트 에어컨 모드
                  "cleaning": "청소 중", "docked": "충전대에 있음", "returning": "충전대로 돌아가는 중", "paused": "잠깐 멈춤",
                  "idle": "쉬는 중", "error": "오류"}   # 로봇청소기
            def temps(d):   # 에어컨이면 맞춘 온도·실내 온도도
                x = d.extra or {}
                bits = ([f"밝기 {x['brightness_pct']}%"] if x.get("brightness_pct") is not None and str(d.state).lower() == "on" else []) \
                    + ([f"맞춘 온도 {x['temperature']}도"] if x.get("temperature") is not None else []) \
                    + ([f"지금 실내 {x['current_temperature']}도"] if x.get("current_temperature") is not None else [])
                return (", " + ", ".join(bits)) if bits else ""
            return Outcome(True, "\n".join(f"{d.name}: {ko.get(str(d.state).lower(), d.state) or '상태를 알려 주지 않는 기기예요'}{temps(d)}" for d in found[:5]))
        if a["op"] == "history":
            return self._home_history(hub, a)
        if a["op"] == "presence":
            return Outcome(False, "나가시거나 퇴근하시거나 일어나시는 때를 자비스가 알 수 없어서, '나가면 ~', '퇴근하면 ~', '아무도 없을 때 ~'는 못 해요. "
                                  "'매일 밤 11시에 불 다 꺼줘'처럼 시각으로 예약할 수는 있어요.")
        if a["op"] == "temps":
            r = hub.call(op="devices")
            rows = [d for d in r["items"] if (d.get("extra") or {}).get("current_temperature") is not None]
            if not rows:
                return Outcome(False, "실내 온도를 알려 주는 기기가 없어요 (홈어시스턴트 에어컨·온도 센서가 있어야 해요).")
            return Outcome(True, "\n".join(f"{d['name']}: 지금 실내 {d['extra']['current_temperature']}도"
                                           + (f", 맞춘 온도 {d['extra']['temperature']}도" if d['extra'].get("temperature") is not None else "") for d in rows))
        if a["op"] == "list":
            r = hub.call(op="devices")
            if not r["items"]:
                return Outcome(False, "기기를 못 찾았어요." + ("\n" + "; ".join(r["errors"]) if r["errors"] else ""))
            if a.get("on_only"):   # 켜진 것만 (조명·플러그·에어컨 같은 'on' 상태)
                on = [d for d in r["items"] if str(d.get("state", "")).lower() == "on"]
                if not on:
                    return Outcome(True, f"지금 켜진 기기가 없어요 (기기 {len(r['items'])}개 확인)."
                                   + ("\n(못 읽은 곳: " + "; ".join(r["errors"]) + ")" if r["errors"] else ""))
                return Outcome(True, f"켜진 기기 {len(on)}개\n" + "\n".join(f"- {d['name']}" for d in on)
                               + ("\n(못 읽은 곳: " + "; ".join(r["errors"]) + ")" if r["errors"] else ""))
            lines = [f"- {d['name']} ({d['kind']}{', ' + d['state'] if d['state'] else ''})" for d in r["items"]]
            return Outcome(True, f"기기 {len(lines)}개\n" + "\n".join(lines))
        from jarvis.mind.understand import split_devices

        names = split_devices(str(a.get("device", "")))
        if len(names) == 1 and names[0] != a.get("device"):   # '선풍기도 꺼줘', '에어컨 선풍기 둘 다'에서 '도'·'둘 다'를 뺀 이름
            a = {**a, "device": names[0]}
        if len(names) > 1:   # '거실 불이랑 안방 불 꺼줘': 이름마다 하나씩 찾음 (전에는 어느 기기인지 물었음)
            found, errors, unclear = [], [], []
            for nm in names:
                f, e = hub.find(nm)
                errors += e
                if len(f) == 1 or (f and re.search(r"((^|\s)다(\s|$)|전부|모두|모든)", text)):
                    found += [d for d in f if d not in found]
                elif f:
                    unclear.append(f"{nm}({', '.join(d.name for d in f)})")
                else:
                    unclear.append(f"{nm}(못 찾음)")
            if unclear:
                return Outcome(False, "어느 기기인지 모르겠어요: " + ", ".join(unclear))
            text = text + " 다"   # 아래의 '여러 개면 고르기'를 건너뜀
        else:
            found, errors = hub.find(a.get("device", ""))
        if not found:
            return Outcome(False, f"'{a.get('device', '')}' 기기를 못 찾았어요. '집 기기 목록 보여줘'로 이름을 확인해 주세요."
                           + ("\n" + "; ".join(errors) if errors else ""))
        if a.get("delay_min") or "at_ts" in a:
            return self._home_later(a, found)
        if len(found) > 1 and not re.search(r"((^|\s)다(\s|$)|전부|모두|모든)", text):   # '다시'의 '다'는 아님
            return Outcome(False, "어느 기기인지 골라 주세요: " + ", ".join(d.name for d in found))
        action, value = a.get("action", "on"), a.get("value")
        if action == "temperature" and isinstance(value, (int, float)) and not (7 <= float(value) <= 35):
            # 홈어시스턴트 climate 기본 범위 DEFAULT_MIN_TEMP 7도·DEFAULT_MAX_TEMP 35도 (developers.home-assistant.io climate entity 문서)
            return Outcome(False, f"{value:g}도는 에어컨·난방 온도로 맞출 수 있는 범위(7~35도) 밖이에요"
                                  + (f". 그만큼 올리거나 내리려면 '{int(value)}도 올려줘'처럼 말씀해 주세요" if float(value) < 7 else "")
                                  + " (바꾸지 않았어요).")   # '아니 3도'가 3도로 맞췄음
        if action == "temp_step" and isinstance(value, (int, float)) and abs(float(value)) > 10:
            return Outcome(False, f"{abs(value)}도는 한 번에 바꾸기엔 너무 커요. 원하는 온도를 '24도로 맞춰줘'처럼 말씀해 주세요 (바꾸지 않았어요).")
        done, ok = [], True
        cond = a.get("if_state")
        if cond:   # '에어컨 꺼져 있으면 켜줘': 상태가 말한 대로일 때만
            ko = {"on": "켜져", "off": "꺼져", "locked": "잠겨"}
            keep = []
            for d in found:
                st = str(d.state or "").lower()
                hit = st == cond or (cond == "off" and st in ("off", "closed", "unlocked")) or (cond == "on" and st in ("on", "open"))
                if not st or st == "unavailable":
                    done.append(f"{d.name}: 상태를 몰라서 하지 않았어요")
                    ok = False
                elif hit:
                    keep.append(d)
                else:
                    done.append(f"{d.name}: {ko.get(cond, cond)} 있지 않아서 그대로 뒀어요")
            found = keep
        for d in found:
            if d.kind == "lock":
                say, did = {"on": ("잠금 풀기", "잠금을 풀었어요"), "off": ("잠그기", "잠갔어요")}.get(action, (action, action))
            elif d.kind == "cover":
                say, did = {"on": ("열기", "열었어요"), "off": ("닫기", "닫았어요")}.get(action, (action, action))
            else:
                _n = value if isinstance(value, (int, float)) else 0
                say, did = {"on": ("켜기", "켰어요"), "off": ("끄기", "껐어요"),
                            "brightness": (f"밝기 {value}%", f"밝기를 {value}%로 맞췄어요"),
                            "brightness_step": (f"밝기 {'+' if _n > 0 else ''}{value}%", f"밝기를 {abs(_n)}% {'올렸어요' if _n > 0 else '내렸어요'}"),
                            "temp_step": (f"온도 {'+' if _n > 0 else ''}{value}도", f"온도를 {abs(_n)}도 {'올렸어요' if _n > 0 else '내렸어요'}"),
                            "temperature": (f"온도 {value}도", f"온도를 {value}도로 맞췄어요"),
                            "volume_up": ("소리 키우기", "소리를 키웠어요"), "volume_down": ("소리 줄이기", "소리를 줄였어요"),
                            "oscillate": ("회전 켜기" if value else "회전 멈추기", "회전을 켰어요" if value else "회전을 멈췄어요"),
                            "fan_percent": (f"바람 {value}%", f"바람을 {value}%로 맞췄어요"),
                            "speed_up": ("바람 세게", "바람을 세게 했어요"), "speed_down": ("바람 약하게", "바람을 약하게 했어요"),
                            "hvac_mode": (f"{_MODE_KO.get(str(value), value)} 모드", f"{_MODE_KO.get(str(value), value)} 모드로 바꿨어요"),
                            "color": (f"색 {value}", f"색을 바꿨어요 ({value})"),
                            "color_temp": ("따뜻한 색" if _n < 4000 else "차가운 색", f"{'따뜻한' if _n < 4000 else '차가운'} 색({value}K)으로 바꿨어요")}.get(action, (action, action))
            gate_name = "home_risky" if d.risky else "home"
            if not self.gate.allow(gate_name, f"{d.name} {say}"):
                done.append(f"{d.name}: 하지 않았어요")
                ok = False
                continue
            try:
                hub.call(op="act", device=asdict(d), action=action, value=value)
            except ValueError as e:   # 그 서비스로는 못 하는 조작 (엉뚱하게 켜지 않음)
                if action in ("color", "color_temp"):
                    done.append(f"{d.name}: 색 바꾸기는 홈어시스턴트 기기만 돼요 ({e})")
                else:
                    done.append(f"{d.name}: 못 했어요 ({e})" if action not in ("brightness_step", "temp_step")
                                else f"{d.name}: 조금씩 바꾸기는 홈어시스턴트 기기만 돼요. '밝기 40%로', '24도로'처럼 숫자로 말씀해 주세요 ({e})")
                ok = False
                continue
            done.append(f"{d.name}: {did}")
            if action in ("on", "off"):
                self.last_home = (time.time(), asdict(d), action, str(d.state or "").lower())
                self.home_hist = ([h for h in (getattr(self, "home_hist", None) or []) if time.time() - h[0] <= 1800] + [self.last_home])[-10:]
        if a.get("for_min") and ok and found:   # '거실 불 30분 동안 켜줘': 그 시간 뒤에 반대로 (한 번짜리 예약)
            from datetime import datetime as dt_

            n = int(a["for_min"])
            back = f"{a.get('device', '').strip()} {'꺼줘' if action == 'on' else '켜줘'}"
            due = time.time() + n * 60
            if 1 <= n <= 24 * 60 and self.gate.allow("home_schedule", f"{dt_.fromtimestamp(due):%H:%M}에 '{back}' 하기 예약"):
                sid = self.memory.add_schedule("task", back, f"once:{int(due)}", due)
                done.append(f"{n}분 뒤 {dt_.fromtimestamp(due):%H:%M}에 '{back}' 할게요 (예약 {sid}번, 취소는 /예약취소 {sid}).")
        return Outcome(ok, "\n".join(done))

    last_home = None    # (시각, 기기, 한 조작 on/off, 하기 전 상태)
    open_wait = 0.5     # '메모장 열고 ~ 써줘'에서 창이 뜨길 기다리는 한 번 (시험에서는 0)
    last_action_name = None

    def _home_undo(self, hub, a) -> Outcome:
        """자비스가 30분 안에 켜거나 끈 기기 하나만 반대로 (전 상태가 on/off 면 그 상태로). 늘 평소 안전 장치를 거침."""
        lh = self.last_home
        if lh is None or time.time() - lh[0] > 1800:
            return Outcome(False, "되돌릴 게 없어요. 되돌리기는 자비스가 30분 안에 켜거나 끈 집 기기 하나만 할 수 있어요. "
                                  "앞 창에서 방금 한 걸 되돌리려면 '실행 취소'라고 해 주세요 (Ctrl+Z).")
        t0, dev, did, before = lh
        expect = a.get("expect") or ""
        lc = getattr(self, "last_ctx", None)
        if not expect and lc and lc[0] == "home" and lc[1].get("action") not in (None, "on", "off", "toggle") and time.time() - lc[3] < 600:
            return Outcome(False, f"온도·밝기·세기 바꾸기는 아직 되돌리지 못해요. 원래 값을 말씀해 주세요 (예: '{lc[1].get('device') or dev['name']} 25도로').")
        if not expect and self.last_action_name != "home":
            return Outcome(False, f"바로 앞에 한 일은 집 기기가 아니라서 되돌리지 않았어요. 집 기기라면 '방금 켠 {dev['name']} 다시 꺼줘'처럼 말해 주세요.")
        if expect and expect != did:   # '아까 끈 거 다시 켜': 30분 안에 끈 것 중 가장 최근 것
            hit = next((h for h in reversed(getattr(self, "home_hist", None) or []) if h[2] == expect and time.time() - h[0] <= 1800), None)
            if hit is None:
                verb = ("잠금 풀기" if did == "on" else "잠그기") if dev.get("kind") == "lock" else ("켜기" if did == "on" else "끄기")
                return Outcome(False, f"방금 자비스가 한 건 {dev['name']} {verb}예요. 30분 안에 {'켠' if expect == 'on' else '끈'} 기기가 없어서 그대로 뒀어요.")
            t0, dev, did, before = hit
        said = str(a.get("device") or "").strip()
        if said:   # '방금 켠 불 다시 꺼줘': 말한 기기가 방금 그 기기일 때만
            from jarvis.parts.home import Device as _Dev, match

            if not match([_Dev(**dev)], said):
                return Outcome(False, f"방금 자비스가 켜거나 끈 건 {dev['name']}이라서 '{said}'은(는) 그대로 뒀어요. "
                                      f"'{said}'을(를) 바꾸려면 '{said} 꺼줘'처럼 말해 주세요.")
        back = before if before in ("on", "off") and before != did else ("off" if did == "on" else "on")
        from jarvis.parts.home import Device

        d = Device(**dev)
        word = ("잠금 풀기" if back == "on" else "잠그기") if d.kind == "lock" else (("열기" if back == "on" else "닫기") if d.kind == "cover" else ("켜기" if back == "on" else "끄기"))
        if not self.gate.allow("home_risky" if d.risky else "home", f"{d.name} {word} (되돌리기)"):
            return Outcome(False, f"{d.name}: 하지 않았어요")
        try:
            hub.call(op="act", device=dev, action=back, value=None)
        except ValueError as e:
            return Outcome(False, f"{d.name}: 못 했어요 ({e})")
        self.last_home = None   # 같은 걸 두 번 되돌리지 않음
        mins = max(1, int((time.time() - t0) // 60))
        return Outcome(True, f"{d.name}: {mins}분 전에 한 {'켜기' if did == 'on' else '끄기'}를 되돌렸어요 ({word}).")

    def _do_computer_task(self, a, u, text) -> Outcome:
        if self._part(Kind.LANGUAGE) is None:
            return Outcome(False, "여러 걸음 화면 조작은 언어 부품(Ollama)이 켜져 있어야 해요.")
        r = self.agent.run(a.get("goal") or u.get("goal") or text)
        body = "\n".join(r.steps) or "(한 일 없음)"
        return Outcome(r.ok, f"{r.reason}\n{body}")

    def _do_browse(self, a, u, text) -> Outcome:
        if self._part(Kind.LANGUAGE) is None:
            return Outcome(False, "브라우저 조작은 언어 부품(Ollama)이 켜져 있어야 해요.")
        if self._part(Kind.BROWSE) is None:
            return Outcome(False, "브라우저 부품이 없어요. pip install playwright 후 python -m playwright install chromium 을 해 주세요.")
        r = self.browser_agent.run(a.get("goal") or u.get("goal") or text, a.get("url", ""))
        body = "\n".join(r.steps) or "(한 일 없음)"
        return Outcome(r.ok, f"{r.reason}\n{body}")

    def _do_schedule(self, a, u, text) -> Outcome:
        from jarvis.mind.schedule import describe, next_due, parse

        if a.get("op") == "list":   # '예약된 거 뭐 있어' (/예약 과 같음)
            import time as time_

            rows = self.memory.schedules()
            if not rows:
                return Outcome(True, "반복 예약이 없어요. '매일 9시에 ~'처럼 말씀하시면 만들어요.")
            return Outcome(True, "반복 예약:\n" + "\n".join(
                f"{sid}. {describe(every)} {'알림' if kind == 'remind' else '할 일'}: {txt} (다음 {time_.strftime('%m-%d %H:%M', time_.localtime(due))})"
                for sid, kind, txt, every, due in rows) + f"\n끄려면 '{rows[0][0]}번 예약 취소'라고 해 주세요.")
        if a.get("op") == "cancel_all":   # '반복 예약 다 꺼': 지우지 않고 다 끔, 먼저 물음
            rows = self.memory.schedules()
            if not rows:
                return Outcome(True, "켜져 있는 반복 예약이 없어요.")
            if not self.gate.allow("schedule_cancel_all", f"반복 예약 {len(rows)}개를 다 끌까요? (지우지 않고 꺼 둬요)\n" + "\n".join(f"- {describe(e)} '{t}'" for _, _, t, e, _ in rows[:10])):
                return Outcome(False, "알겠어요, 그대로 둘게요.")
            for r_ in rows:
                self.memory.stop_schedule(r_[0])
            return Outcome(True, f"반복 예약 {len(rows)}개를 껐어요 (지우지 않았어요).")
        if a.get("op") == "cancel" and a.get("word"):   # '날씨 예약 취소': 그 말이 든 반복 예약
            w = str(a["word"]).replace(" ", "")
            w2 = re.sub(r"(끄는|끌|끄기|끄던)$", "꺼", re.sub(r"(켜는|켤|켜기|켜던)$", "켜", re.sub(r"(여는|열기)$", "열어", w)))   # '불 끄는 예약 취소' -> '불꺼' (전에는 못 찾았음)
            hit = [r_ for r_ in self.memory.schedules() if w in str(r_[2]).replace(" ", "") or w2 in str(r_[2]).replace(" ", "")]
            if not hit and self._part(Kind.CALENDAR) is not None:   # '치과 예약 취소해': 자비스 예약이 아니면 캘린더 일정 지우기로 (먼저 물음)
                return self._do_calendar({"op": "delete", "text": text}, u, text)
            if not hit:
                return Outcome(False, f"'{a['word']}'이(가) 든 반복 예약이 없어요. 병원·가게 예약은 그곳에서 취소해 주세요. ('예약 뭐 있어'로 자비스 예약을 볼 수 있어요)")
            if len(hit) > 1:
                return Outcome(False, f"'{a['word']}' 예약이 {len(hit)}개예요. 번호로 말씀해 주세요 ('1번 예약 취소'):\n"
                               + "\n".join(f"{r_[0]}. {describe(r_[3])} '{r_[2]}'" for r_ in hit))
            self.memory.stop_schedule(hit[0][0])
            return Outcome(True, f"{hit[0][0]}번 예약을 껐어요 (지우지 않았어요): {describe(hit[0][3])} '{hit[0][2]}'")
        if a.get("op") == "cancel":   # '1번 예약 취소': 지우지 않고 끔 (/예약취소 와 같음)
            sid = int(a.get("id", 0))
            rows = {r[0]: r for r in self.memory.schedules()}
            if sid not in rows:
                return Outcome(False, f"{sid}번 예약이 없거나 이미 꺼져 있어요. '예약 뭐 있어'로 확인해 주세요.")
            self.memory.stop_schedule(sid)
            return Outcome(True, f"{sid}번 예약을 껐어요: {describe(rows[sid][3])} '{rows[sid][2]}'")
        if a.get("op") == "once":   # '10분 뒤에 메일 확인해줘': 그 시각에 한 번 그 말을 다시 처리 (보기만 하는 일)
            import time as time_
            from datetime import datetime as dt_

            from jarvis.mind.when import ko_day

            due = float(a["at_ts"]) if "at_ts" in a else time_.time() + int(a.get("delay_min", 0)) * 60
            if not (30 <= due - time_.time() <= 48 * 3600):
                return Outcome(False, "그 시각은 이미 지났거나 너무 멀어요. 지금부터 48시간 안으로 말씀해 주세요 (지금 하지도 않았어요).")
            cmd = re.sub(r"\s+", " ", str(a.get("text") or "")).strip()
            sid = self.memory.add_schedule("task", cmd, f"once:{int(due)}", due)
            d = dt_.fromtimestamp(due)
            when = f"{ko_day(d)} {d:%H:%M}" if d.date() != dt_.now().date() else f"{d:%H:%M}"
            return Outcome(True, f"{when}에 '{cmd}' 할게요. 예약 {sid}번, 취소는 /예약취소 {sid}.")
        sch = a if a.get("every") else parse(text)
        if not sch:
            return Outcome(False, "언제 반복할지 못 알아들었어요. 예: '매일 9시에 ~', '30분마다 ~ 알려줘', '매주 월요일 10시에 ~'")
        if sch["kind"] == "remind" and not str(sch.get("text") or "").strip():   # '1분마다 알려줘': 무엇을 알릴지 없음
            return Outcome(False, "무엇을 알려 드릴까요? 예: '30분마다 물 마시라고 알려줘'")
        due = next_due(sch["every"])
        sid = self.memory.add_schedule(sch["kind"], sch["text"], sch["every"], due)
        what = "알려 드릴게요" if sch["kind"] == "remind" else "할게요"
        when = describe(sch["every"])
        pm_note = ""
        hm = re.search(r"(\d{1,2})\s*시", text)
        if hm and 1 <= int(hm.group(1)) <= 6 and not re.search(r"(오전|오후|새벽|아침|저녁|밤)", text) and re.search(r":1[3-8]:", sch["every"] + ":"):
            pm_note = f" 오후 {int(hm.group(1))}시로 했어요. 새벽이면 '새벽 {int(hm.group(1))}시'라고 말해 주세요."
        if sch.get("default_time"):
            hh_ = int(sch["every"].split(":")[-2])
            pm_note += f" 시각을 안 말씀하셔서 {'오전' if hh_ < 12 else '오후'} {hh_ if hh_ <= 12 else hh_ - 12}시로 했어요. 바꾸려면 시각을 같이 말해 주세요."
        return Outcome(True, f"{when}{'' if when.endswith('마다') else '에'} '{sch['text']}' {what}. (예약 {sid}번, /예약 으로 보기){pm_note}")

    def _do_code_project(self, a, u, text) -> Outcome:
        from jarvis.mind.project import ProjectCoder

        lang = self._part(Kind.LANGUAGE)
        if lang is None:
            return Outcome(False, "프로젝트 코딩은 언어 부품(Ollama)이 켜져 있어야 해요.")
        pc = ProjectCoder(lang, self.gate, self.backups_dir, self.code_max_tries)
        r = pc.run(a.get("folder", ""), a.get("goal") or u.get("goal") or text)
        if r.backup:
            self.last_backup = r.backup
            return Outcome(r.ok, r.text + "\n되돌리려면 /되돌리기")
        return Outcome(r.ok, r.text)

    def _do_write_code(self, a, u, text) -> Outcome:
        """코드 쓰기 -> 실행 -> 오류 보고 고치기 (최대 code_max_tries 번)."""
        lang = self._part(Kind.LANGUAGE)
        if lang is None:
            return Outcome(False, "코드를 쓰려면 언어 부품(Ollama)이 켜져 있어야 해요. 직접 쓴 코드는 ```python 으로 보내 주시면 실행할게요.")
        goal = a.get("goal") or u.get("goal") or text
        coder = self._part(Kind.CODE)
        context = ""
        for i in range(self.code_max_tries):
            code = str(lang.call(mode="code", text=goal, context=context))
            detail = "격리 폴더에서 코드를 실행할게요:\n" + code[:400]
            if not self.gate.allow("run_code", detail):
                return Outcome(False, "코드를 실행하지 않았어요.", {"code": code})
            r = coder.call(code=code)
            if r.ok:
                # 오류 없이 돌아도 결과가 틀릴 수 있어서, 결과가 요청을 이뤘는지 한 번 더 본다
                verdict = lang.call(mode="check", text=goal, content=r.stdout)
                if verdict.get("ok"):
                    self.last_code = code
                    return Outcome(True, f"{i + 1}번 만에 됐어요.\n실행 결과:\n{r.stdout.strip()}", {"code": code})
                context = f"코드:\n{code}\n실행 결과:\n{r.stdout[-1500:]}\n요청과 다른 점: {verdict.get('why', '')}"
                continue
            context = f"코드:\n{code}\n오류:\n{r.stderr[-1500:]}"
        return Outcome(False, f"{self.code_max_tries}번 고쳐 봤지만 실패했어요.\n마지막 오류:\n{context[-800:]}")

    def _do_run_code(self, a, u, text) -> Outcome:
        code = a.get("code")
        if not code:
            return Outcome(False, "실행할 코드를 ```python ... ``` 으로 감싸서 보내 주세요.")
        part = self._part(Kind.CODE)
        if part is None:   # 코드 실행 부품이 꺼져 있으면 오류 대신 그렇게 말함 (전에는 'NoneType' 오류를 그대로 보여 줌)
            return Outcome(False, "코드 실행 부품(격리 폴더 파이썬)이 지금 없어서 실행하지 않았어요. 자비스를 다시 켜면 같이 켜져요.")
        r = part.call(code=code)
        if r.ok:
            self.last_code = code
            return Outcome(True, ("실행 결과:\n" + r.stdout).strip(), {"path": r.path, "code": code})
        return Outcome(False, "실행 중 오류:\n" + r.stderr.strip())

    # --- 피드백 ------------------------------------------------------------
    def _repair_skill(self, name: str, error: str, kwargs: dict) -> Outcome | None:
        """기술이 실패하면 오류를 보고 고쳐서 새 버전으로 저장한다 (Hermes Agent 의 '쓰면서 고치기').

        고친 코드는 격리 폴더에서 다시 돌려 보고 성공할 때만 저장한다. 예전 버전은 versions 폴더에 남는다.
        """
        lang = self._part(Kind.LANGUAGE)
        meta = self.skills.meta(name)
        if lang is None or meta is None:
            return None
        if not self.gate.allow("save_skill", f"기술 '{name}'이(가) 실패해서 고쳐 볼게요."):
            return None
        old = (self.skills._dir(name) / "skill.py").read_text(encoding="utf-8")
        for _ in range(self.code_max_tries):
            code = str(lang.call(mode="code", text=(
                f"아래 기술 코드가 실패했다. 같은 일을 하도록 고쳐라. run(**kwargs) 함수를 꼭 남겨라. 목적: {meta.description}"),
                context=f"코드:\n{old}\n오류:\n{error[-1500:]}"))
            if "def run(" not in code:
                continue
            backup = (self.skills._dir(name) / "skill.py").read_text(encoding="utf-8")
            self.skills.save(name, meta.description, code, triggers=meta.triggers)
            r = self.skills.run(name, **kwargs)
            if r.ok:
                return Outcome(True, f"기술 '{name}'이(가) 실패해서 고쳤어요 (새 버전 저장).\n{r.output}")
            # 고친 것도 실패하면 이전 코드로 되돌리고(버전 기록은 남음) 다시 시도
            self.skills.save(name, meta.description, backup, triggers=meta.triggers)
            old, error = code, r.error
        return None

    # --- 날씨·상황 보고 ----------------------------------------------------
    def _do_weather(self, a, u, text) -> Outcome:
        from jarvis.mind.understand import weather_args

        if a.get("op") == "watch_refuse":
            return Outcome(False, "비나 눈이 올 때 알려 드리는 건 아직 못 해요 (날씨를 계속 지켜보는 기능이 없어요). "
                                  "대신 '매일 아침 7시에 날씨 알려줘'라고 하시면 매일 그 시각에 날씨를 알려 드려요.")
        w = self._part(Kind.WEATHER)
        if w is None:
            return Outcome(False, "날씨 부품을 쓸 수 없어요.")
        if "day" not in a:
            a = {**weather_args(text), **a}
        if a.get("days") and (len(a["days"]) > 1 or a.get("partial")):   # '주말 날씨', '이번 주 날씨': 날마다 한 줄 (전에는 오늘만 말했음)
            lines = []
            for dd in a["days"]:
                try:
                    lines.append(str(w.call(op="summary", place=a.get("place", ""), day=int(dd))["text"]).split("\n")[0])
                except LookupError as e:
                    return Outcome(False, str(e))
                except ValueError:
                    break
                except Exception as e:
                    return Outcome(False, f"날씨를 못 가져왔어요 (인터넷 연결 확인): {e}")
            note = "\n(예보는 오늘부터 7일까지라 그 안의 날만 보여 드려요.)" if a.get("partial") else ""
            return Outcome(bool(lines), ("\n".join(lines) or "그날 날씨는 아직 없어요.") + note)
        if int(a.get("day", 0) or 0) > 6:
            return Outcome(False, "그날은 예보(오늘부터 7일) 밖이라 아직 날씨를 알 수 없어요.")
        air = bool(re.search(r"(미세\s*먼지|초미세|황사|공기\s*(질|어때|안\s*좋)|대기\s*질)", text)) and int(a.get("day", 0) or 0) == 0
        try:
            r = w.call(op="air" if air else "summary", place=a.get("place", ""), day=int(a.get("day", 0) or 0))   # '미세먼지 어때' (전에는 날씨만 말했음)
        except LookupError as e:
            return Outcome(False, str(e))
        except Exception as e:
            return Outcome(False, f"날씨를 못 가져왔어요 (인터넷 연결 확인): {e}")
        return Outcome(True, r["text"])

    def _do_worktime(self, a, u, text) -> Outcome:
        """'퇴근까지 얼마나 남았어': 정결 님이 말한 퇴근 시간(기억)으로만 셈. 짐작하지 않음."""
        from datetime import datetime as dt_

        from jarvis.mind.understand import korean_numbers

        hit = None
        for f in self.memory.facts("퇴근", k=10):
            if "퇴근" not in f:
                continue
            m = re.search(r"(오전|오후|저녁|밤)?\s*(\d{1,2})\s*시\s*(반|(\d{1,2})\s*분)?", korean_numbers(f))
            if m:
                h = int(m.group(2)) % 24
                if m.group(1) in ("오후", "저녁", "밤") and h < 12:
                    h += 12
                elif not m.group(1) and 1 <= h <= 9:
                    h += 12   # '6시 퇴근': 아침 6시 퇴근은 드물어서 저녁으로 (말에 오전이 있으면 오전)
                hit = (h, 30 if m.group(3) == "반" else int(m.group(4) or 0), f)
                break
        if not hit:
            return Outcome(False, "퇴근 시간을 아직 몰라요. '나 6시 퇴근이야 기억해'라고 하시면 다음부터 셈해 드려요.")
        now = dt_.now()
        end = now.replace(hour=hit[0], minute=hit[1], second=0, microsecond=0)
        if end <= now:
            return Outcome(True, f"퇴근 시간({end:%H:%M})이 지났어요. 수고하셨어요.")
        mins = int((end - now).total_seconds() // 60)
        return Outcome(True, f"{end:%H:%M} 퇴근까지 {mins // 60}시간 {mins % 60}분 남았어요 (기억한 말: {hit[2]}).")

    def _do_notyet(self, a, u, text) -> Outcome:
        """아직 만들지 않은 일: 언어 부품이 지어내지 않게 규칙으로 바로 못 한다고 답함."""
        return Outcome(False, str(a.get("say") or "그건 아직 못 해요."))

    def _do_briefing(self, a, u, text) -> Outcome:
        from jarvis.mind.briefing import brief

        if a.get("op") == "auto_info":   # '매일 아침 브리핑해줘': 이미 하는 일
            on = bool(getattr(self.app.cfg.proactive, "morning_brief", False))
            return Outcome(True, ("아침(5~11시)에 PC를 처음 쓰실 때 날씨·일정·메일을 한 번에 알려 드려요. 지금 켜져 있어요. "
                                  "정해진 시각에 받고 싶으시면 '아침 브리핑 7시로'라고 해 주세요.") if on else
                           "아침 브리핑이 꺼져 있어요. 설정(config)의 morning_brief 를 켜시거나, '아침 브리핑 7시로'라고 하시면 그 시각에 알려 드려요.")
        return Outcome(True, brief(self.app))

    # --- PC 상태·조작 -----------------------------------------------------
    def _do_system(self, a, u, text) -> Outcome:
        from jarvis.core import system as sysm
        from jarvis.mind.understand import system_args

        if not a.get("op"):
            a = system_args(text) or {"op": "status"}
        op = a["op"]
        if op == "ping":   # 'google.com 핑': 보기만 함
            return Outcome(True, sysm.ping(str(a.get("host") or "")))
        if op == "specs":   # '컴퓨터 사양 알려줘' (전에는 대화로 갔음)
            try:
                return Outcome(True, sysm.specs_text())
            except Exception as e:
                return Outcome(False, f"PC 사양을 못 읽었어요: {e}")
        if op == "disk":   # 'D드라이브 남은 용량': 그 드라이브만 (보기만)
            import os as os_
            import shutil as sh_
            from pathlib import Path as P_

            root = P_(f"{a.get('drive', 'C')}:/")
            if os_.name != "nt":
                return Outcome(False, "드라이브 용량 보기는 윈도우에서만 해요.")
            if not root.exists():
                return Outcome(False, f"{a.get('drive', 'C')} 드라이브를 찾지 못했어요.")
            u_ = sh_.disk_usage(root)
            return Outcome(True, f"{a.get('drive')} 드라이브: 남은 공간 {u_.free / 2**30:.1f}GB / 전체 {u_.total / 2**30:.1f}GB ({u_.used / u_.total * 100:.0f}% 사용 중)")
        if op == "status":
            try:
                return Outcome(True, sysm.status_text())
            except Exception as e:
                return Outcome(False, f"PC 상태를 못 읽었어요: {e}")
        if op == "cpu_temp":   # psutil.sensors_temperatures: 리눅스·FreeBSD 만 (psutil 문서)
            try:
                import psutil

                temps = psutil.sensors_temperatures() if hasattr(psutil, "sensors_temperatures") else {}
            except Exception:
                temps = {}
            if not temps:
                return Outcome(False, "이 PC에서는 CPU 온도를 읽을 수 없어요 (윈도우에서는 psutil 이 온도를 못 읽어요. HWiNFO 같은 프로그램으로 봐 주세요).")
            vals = [f"{x.label or name} {x.current:.0f}도" for name, xs in temps.items() for x in xs][:6]
            return Outcome(True, "온도: " + ", ".join(vals))
        if op == "proc_mem":
            import psutil

            said = str(a.get("name", "")).strip()
            exe = {"크롬": "chrome", "엣지": "msedge", "디스코드": "discord", "카톡": "kakaotalk", "카카오톡": "kakaotalk", "obs": "obs",
                   "스팀": "steam", "마크": "javaw", "마인크래프트": "javaw", "자바": "java", "메모장": "notepad", "웨일": "whale"}.get(said.lower(), said.lower())
            total, n = 0, 0
            for p in psutil.process_iter(["name", "memory_info"]):
                try:
                    if exe and exe in (p.info["name"] or "").lower():
                        total += p.info["memory_info"].rss
                        n += 1
                except Exception:
                    continue
            if not n:
                return Outcome(False, f"'{said}' 프로그램이 지금 안 켜져 있어요.")
            return Outcome(True, f"{said}: 메모리 {total / 1024 ** 2:,.0f}MB (프로세스 {n}개 합)")
        if op == "ip":   # 이 PC 안쪽(공유기 안) 주소만. 바깥 주소는 다른 누리집에 물어야 해서 하지 않음
            import socket

            import psutil

            ips = [f"{nic}: {x.address}" for nic, xs in psutil.net_if_addrs().items() for x in xs
                   if x.family == socket.AF_INET and not x.address.startswith(("127.", "169.254."))]
            return Outcome(bool(ips), ("이 PC 주소 (집 공유기 안쪽):\n" + "\n".join(ips[:5])) if ips else "연결된 네트워크 주소가 없어요.")
        if op == "uptime":
            from datetime import datetime as dt_

            import psutil

            bt = dt_.fromtimestamp(psutil.boot_time())
            up = int(time.time() - psutil.boot_time())
            return Outcome(True, f"마지막으로 켠(다시 시작한) 때: {bt:%m-%d %H:%M}, 켜진 지 {up // 86400}일 {up % 86400 // 3600}시간 {up % 3600 // 60}분")
        if op == "display":   # GetSystemMetrics: SM_CXSCREEN 0, SM_CYSCREEN 1, SM_CMONITORS 80 (Microsoft 문서)
            try:
                import ctypes

                u32 = ctypes.windll.user32
            except Exception:
                return Outcome(False, "화면 해상도는 윈도우에서만 볼 수 있어요.")
            return Outcome(True, f"주 모니터 {u32.GetSystemMetrics(0)}x{u32.GetSystemMetrics(1)}, 모니터 {u32.GetSystemMetrics(80)}개 "
                                 "(윈도우 배율이 100%가 아니면 실제보다 작게 나올 수 있어요)")
        if op == "wifi_name":
            return Outcome(False, "와이파이 이름 보기는 아직 못 해요. 작업 표시줄의 와이파이 아이콘에서 확인해 주세요.")
        if op == "empty_trash":   # 되돌릴 수 없는 지우기는 하지 않음
            return Outcome(False, "휴지통 비우기는 되돌릴 수 없어서 자비스가 하지 않아요. 휴지통을 열어 직접 '휴지통 비우기'를 눌러 주세요.")
        if op == "settings_page":   # 윈도우 설정 화면 (ms-settings: 주소, Microsoft 문서). 무선·테마를 직접 바꾸지는 않음
            page = str(a.get("page", ""))
            if page not in ("bluetooth", "network-wifi", "colors", "display", "sound", "notifications", "windowsupdate", "appsfeatures",
                            "nightlight", "privacy-microphone", "privacy-webcam", "powersleep", "defaultapps", "storagesense",
                            "mousetouchpad", "keyboard", "taskbar", "personalization-background", "dateandtime", "regionlanguage",
                            "network-airplanemode", "network-mobilehotspot", "lockscreen", "batterysaver", "apps-volume", "sound-devices",
                            "startupapps", "windowsupdate-optionalupdates", "printers", "windowsdefender", "network-vpn"):   # Microsoft 문서 'Launch the Windows Settings app' 표에 있는 주소
                return Outcome(False, "어느 설정 화면인지 모르겠어요.")
            if not self.gate.allow("open_app", f"윈도우 설정 '{a.get('said')}' 화면 열기"):
                return Outcome(False, "알겠어요, 열지 않았어요.")
            uri = f"ms-settings:{page}"
            opener = self.open_url
            if opener is None:
                import os as os_

                if not hasattr(os_, "startfile"):
                    return Outcome(False, "윈도우 설정 화면은 윈도우에서만 열 수 있어요.")
                opener = os_.startfile
            opener(uri)
            what = {"bluetooth": "켜고 끄기", "network-wifi": "켜고 끄기", "colors": "어두운/밝은 모드 고르기", "nightlight": "켜고 끄기",
                    "network-mobilehotspot": "켜고 끄기", "batterysaver": "켜고 끄기", "lockscreen": "배경 바꾸기",
                    "apps-volume": "프로그램별 소리 바꾸기", "sound": "소리 나오는 장치 고르기"}.get(page, "바꾸기")
            return Outcome(True, f"윈도우 '{a.get('said')}' 설정 화면을 열었어요. {what}는 그 화면에서 직접 눌러 주세요 (자비스가 대신 바꾸지는 않아요).")
        if op == "battery":
            try:
                import psutil

                b = psutil.sensors_battery()
            except Exception:
                b = None
            if b is None:
                return Outcome(True, "이 PC에서는 배터리를 읽을 수 없어요 (배터리가 없는 데스크톱일 수 있어요).")
            left = "" if b.power_plugged or b.secsleft in (None, -1, -2) or b.secsleft < 0 else f", 약 {int(b.secsleft // 3600)}시간 {int(b.secsleft % 3600 // 60)}분 남음"
            return Outcome(True, f"배터리 {b.percent:.0f}%" + (" (충전 중)" if b.power_plugged else left))
        if op == "sleep":
            import sys as sys_

            if sys_.platform != "win32" and self.sleep_run is None:
                return Outcome(False, "윈도우에서만 할 수 있어요.")
            if not self.gate.allow("system_sleep", "지금 컴퓨터를 절전 모드로 할까요? 방송·녹화·다운로드가 멈춰요."):
                return Outcome(False, "알겠어요, 절전하지 않았어요.")
            try:
                (self.sleep_run or sysm.sleep_now)()
            except Exception as e:
                return Outcome(False, f"절전하지 못했어요: {e}")
            return Outcome(True, "절전 모드로 들어갔어요.")
        if op == "monitor_off":
            import sys as sys_

            if sys_.platform != "win32" and self.monitor_off is None:
                return Outcome(False, "윈도우에서만 할 수 있어요.")
            if not self.gate.allow("system_monitor", "모니터를 끌게요 (마우스를 움직이면 다시 켜져요)"):
                return Outcome(False, "알겠어요, 끄지 않았어요.")
            try:
                (self.monitor_off or sysm.monitor_off)()
            except Exception as e:
                return Outcome(False, f"모니터를 끄지 못했어요: {e}")
            return Outcome(True, "모니터를 껐어요. 마우스를 움직이면 다시 켜져요.")
        if op == "top":
            try:
                return Outcome(True, sysm.top_processes(str(a.get("by") or "both")))
            except Exception as e:
                return Outcome(False, f"프로그램 사용량을 못 읽었어요: {e}")
        if op == "net":
            from jarvis.core import netcheck

            return Outcome(True, netcheck.text(netcheck.check(connect=self.net_connect)))
        if op in ("shutdown", "restart"):
            import subprocess
            import sys as sys_

            mins = max(1, int(a.get("minutes", 1) or 1))
            what = "다시 시작을" if op == "restart" else "끄기를"
            if not self.gate.allow("system_shutdown", f"{mins}분 뒤 컴퓨터 {what} 예약할까요? 저장 안 한 작업은 잃을 수 있어요."):
                return Outcome(False, "알겠어요, 예약하지 않았어요.")
            if sys_.platform != "win32" and self.shutdown_run is None:
                return Outcome(False, "윈도우에서만 할 수 있어요.")
            r = (self.shutdown_run or subprocess.run)(["shutdown", "/r" if op == "restart" else "/s", "/t", str(mins * 60)],
                                                       capture_output=True, text=True)
            if getattr(r, "returncode", 1) != 0:
                return Outcome(False, f"예약하지 못했어요: {(getattr(r, 'stderr', '') or '').strip()[:120]}")
            from datetime import datetime as dt_
            from datetime import timedelta as td_

            return Outcome(True, f"{(dt_.now() + td_(minutes=mins)):%H:%M} 에 컴퓨터 {what} 예약했어요. '컴퓨터 끄기 취소'로 멈출 수 있어요.")
        if op == "shutdown_cancel":
            import subprocess

            r = (self.shutdown_run or subprocess.run)(["shutdown", "/a"], capture_output=True, text=True)
            if getattr(r, "returncode", 1) != 0:
                return Outcome(False, "취소할 끄기 예약이 없거나 취소하지 못했어요.")
            return Outcome(True, "컴퓨터 끄기 예약을 취소했어요.")
        if op == "play_search":
            import urllib.parse
            import webbrowser

            q = str(a.get("query") or "").strip()
            site = getattr(self.app.cfg.connect, "music_site", "youtube")
            url = (f"https://music.youtube.com/search?q={urllib.parse.quote(q)}" if site == "youtube_music"
                   else f"https://www.youtube.com/results?search_query={urllib.parse.quote(q)}")
            if not self.gate.allow("open_url", f"유튜브에서 '{q}' 검색 결과를 열게요"):
                return Outcome(False, "알겠어요, 열지 않았어요.")
            (self.open_url or webbrowser.open)(url)
            return Outcome(True, f"유튜브에서 '{q}' 검색 결과를 열었어요. 원하는 걸 골라 주세요 (자동으로 틀지는 않아요).")
        if op == "brightness":
            return self._screen_brightness(a)
        if op == "app_running":   # '크롬 켜져 있어?': 실행 중인 프로세스 이름만 봄 (켜거나 끄지 않음)
            said = str(a.get("target") or "").strip()
            key = said.lower().replace(" ", "")
            part = {"웨일": "whale", "포토샵": "photoshop", "프리미어": "premiere", "줌": "zoom", "팀즈": "teams", "슬랙": "slack",
                    "노션": "notion", "스포티파이": "spotify", "멜론": "melon", "유튜브뮤직": "youtube music", "카카오톡": "kakaotalk",
                    "비주얼스튜디오코드": "code", "파일탐색기": "explorer", "obs": "obs"}.get(key)
            try:
                if part:
                    import psutil

                    names = sorted({p.info.get("name") or "" for p in psutil.process_iter(["name"]) if part in (p.info.get("name") or "").lower()})
                else:
                    names = sysm.find_processes(said)
            except Exception as e:
                return Outcome(False, f"실행 중인 프로그램을 보지 못했어요: {e}")
            if names:
                return Outcome(True, f"{said} 실행 중이에요 ({', '.join(names)}).")
            return Outcome(True, f"{said} 실행 중인 걸 못 찾았어요. 꺼져 있거나 실행 파일 이름이 달라서 못 찾았을 수 있어요.")
        if op == "volume_get":   # '볼륨 몇이야', '소리 꺼져 있어?': 보기만 (전에는 '소리 꺼져 있어?'가 음소거를 했음)
            try:
                got = sysm.get_volume()
            except Exception as e:
                return Outcome(False, f"소리 크기를 읽지 못했어요: {e}")
            if got is None:
                return Outcome(False, "소리 크기는 윈도우에서 pycaw 가 있어야 볼 수 있어요.")
            lv, muted = got
            return Outcome(True, f"지금 소리는 {round(lv * 100)}%예요" + (" (음소거 중이에요. 풀려면 '음소거 풀어')." if muted else "."))
        try:
            if op in ("volume_up", "volume_down"):
                pct = max(2, min(100, int(a.get("amount", 10) or 10)))
                if not self.gate.allow("system_volume", f"소리 {'키우기' if op == 'volume_up' else '줄이기'} {pct}%"):
                    return Outcome(False, "알겠어요, 소리는 그대로 둘게요.")
                sysm.press_vk(sysm.VK[op], times=max(1, pct // 2))  # 한 번에 2%
                return Outcome(True, f"소리를 {pct}% {'키웠어요' if op == 'volume_up' else '줄였어요'}.")
            if op in ("volume_set", "unmute"):   # 윈도우 소리 장치에 직접 (pycaw: IAudioEndpointVolume)
                v = int(a.get("value", 0))
                if not self.gate.allow("system_volume", f"소리 {v}%로 맞추기" if op == "volume_set" else "음소거 풀기"):
                    return Outcome(False, "알겠어요, 소리는 그대로 둘게요.")
                ok = sysm.set_volume(v / 100) if op == "volume_set" else sysm.set_mute(False)
                if ok is None:
                    if op == "unmute":
                        return Outcome(False, "음소거만 풀려면 pycaw 가 필요해요 (pip install pycaw). 대신 '음소거'라고 하면 켜고 끄기를 번갈아 해요.")
                    return Outcome(False, "숫자로 소리를 맞추려면 pycaw 가 필요해요 (pip install pycaw). '소리 키워줘'·'줄여줘'는 지금도 돼요.")
                return Outcome(True, f"소리를 {v}%로 맞췄어요." if op == "volume_set" else "음소거를 풀었어요.")
            if op == "mute":
                if not self.gate.allow("system_volume", "소리 끄기/켜기"):
                    return Outcome(False, "알겠어요.")
                sysm.press_vk(sysm.VK["mute"])
                return Outcome(True, "소리 끄기를 눌렀어요 (다시 말하면 켜져요).")
            if op in ("media_play_pause", "media_next", "media_prev", "media_stop"):
                if not self.gate.allow("system_media", op):
                    return Outcome(False, "알겠어요.")
                sysm.press_vk(sysm.VK[op])
                return Outcome(True, {"media_play_pause": "재생/일시 정지를 눌렀어요.", "media_next": "다음 곡으로 넘겼어요.",
                                      "media_prev": "이전 곡으로 돌렸어요.", "media_stop": "정지 키를 눌렀어요."}[op])
            if op == "lock":
                if not self.gate.allow("system_lock", "화면 잠그기"):
                    return Outcome(False, "알겠어요, 잠그지 않을게요.")
                sysm.lock_screen()
                return Outcome(True, "화면을 잠갔어요.")
            if op == "close_app":
                target = str(a.get("target", "")).strip()
                names = sysm.find_processes(target) if target else []
                if not names:
                    return Outcome(False, f"'{target}' 프로그램이 실행 중이지 않아요.")
                if not self.gate.allow("system_close", f"{', '.join(names)} 을(를) 닫을까요? (저장 안 한 내용은 프로그램이 물어봐요)"):
                    return Outcome(False, "알겠어요, 닫지 않을게요.")
                for n in names:
                    sysm.close_app(n)
                return Outcome(True, f"{', '.join(names)} 에 닫기를 요청했어요.")
        except OSError as e:
            return Outcome(False, str(e))
        return Outcome(False, "PC 로 무엇을 할지 모르겠어요.")

    # --- 내 PC 파일 찾기 ---------------------------------------------------
    def _do_find_file(self, a, u, text) -> Outcome:
        import os
        from datetime import datetime as dt_

        from jarvis.mind.findfile import find
        from jarvis.mind.understand import find_file_args

        if not a.get("op"):
            a = find_file_args(text)
        if a["op"] in ("read", "open"):
            n = int(a.get("number", 0) or 0)
            if n == 0 and len(self.last_files) == 1:   # '그 파일 열어줘': 찾은 게 하나면 그것
                n = 1
            if not (1 <= n <= len(self.last_files)):
                return Outcome(False, "몇 번 파일인지 모르겠어요. 먼저 '…파일 찾아줘'라고 해 주세요.")
            f = self.last_files[n - 1]
            if a["op"] == "open":
                from jarvis.mind.mailattach import RISKY_EXT

                if os.path.splitext(str(f.path))[1].lower() in RISKY_EXT:   # 실행 파일은 자비스가 열지 않음
                    return Outcome(False, f"'{os.path.basename(str(f.path))}'은(는) 실행 파일이라 자비스가 열지 않아요. 믿을 수 있는 파일이면 직접 열어 주세요.")
                if not self.gate.allow("open_file", f"파일 열기: {f.path}"):
                    return Outcome(False, "알겠어요.")
                opener = getattr(self, "file_opener", None) or getattr(os, "startfile", None)   # 시험에서는 file_opener
                if opener is None:
                    return Outcome(False, "파일 열기는 윈도우에서만 돼요.")
                opener(str(f.path))  # 윈도우가 정한 프로그램으로 엶
                return Outcome(True, f"열었어요: {os.path.basename(f.path)}")
            ask = re.sub(r"\d+\s*번\s*(파일|문서)?", "", str(a.get("task", text))).strip() or "이 파일을 요약해줘"
            return Outcome(True, self.handle_with_files(ask, [f.path]))
        roots = self.file_roots
        dl_cfg = getattr(getattr(self.app, "cfg", None), "connect", None) and getattr(self.app.cfg.connect, "downloads_dir", "")
        if roots is None and dl_cfg:
            from pathlib import Path as P_

            from jarvis.mind.findfile import default_roots

            roots = default_roots() + ([P_(dl_cfg)] if P_(dl_cfg).is_dir() else [])   # 설정에서 바꾼 다운로드 폴더도
        if a.get("folder"):   # '바탕화면에 있는 엑셀 파일': 그 폴더만
            from pathlib import Path as P_

            from jarvis.parts.control import resolve_folder

            fp = resolve_folder(a["folder"])
            if fp and P_(fp).is_dir():
                roots = [P_(fp)]
        found, scanned = find(a.get("query", ""), a.get("exts") or [], a.get("days"), roots=roots)
        if a.get("open_one") and len(found) == 1:   # '보고서 파일 열어줘': 하나만 맞으면 그걸 엶 (먼저 물음)
            self.last_files = found
            return self._do_find_file({"op": "open", "number": 1}, u, text)
        self.last_files = found
        if not found:
            return Outcome(False, f"못 찾았어요 (바탕 화면·다운로드·문서 등 {scanned:,}개 살펴봄).")
        lines = [f"찾은 파일 {len(found)}개 (최근 것부터):"]
        for i, f in enumerate(found, 1):
            lines.append(f"{i}. {os.path.basename(f.path)} ({f.size / 1024:,.0f}KB, {dt_.fromtimestamp(f.mtime):%m-%d %H:%M})\n   {os.path.dirname(f.path)}")
        lines.append("'1번 파일 읽어줘' 또는 '1번 파일 열어줘'라고 하시면 돼요.")
        return Outcome(True, "\n".join(lines))

    # --- 치지직 방송 채팅·디스코드 ------------------------------------------------
    def _do_stream_chat(self, a, u, text) -> Outcome:
        from jarvis.mind.understand import chzzk_args

        if not a.get("op"):
            a = chzzk_args(text)
        chat = getattr(self.app, "chzzk", None)
        op = a["op"]
        if op == "answers":
            return self._chat_answers()
        if chat is None:
            return Outcome(False, "치지직이 연결되어 있지 않아요. `연결.bat` > 치지직에서 연결해 주세요.")
        if op == "status":
            return Outcome(True, "치지직 채팅: " + ("받는 중" if chat.connected else f"연결 안 됨 ({chat.last_error or '연결 중'})"))
        if op in ("read_on", "read_off"):
            what = "후원" if a.get("what") == "donation" else "채팅"
            setattr(self.app.cfg.connect, "chzzk_read_donations" if what == "후원" else "chzzk_read_aloud", op == "read_on")
            return Outcome(True, f"이제 {what}을 소리 내어 읽을게요. 방송에 소리가 같이 나갈 수 있어요." if op == "read_on" else f"{what} 읽기를 껐어요.")
        if op == "donations":
            from jarvis.remote.chzzk import donation_line

            from datetime import datetime as dt_

            start = dt_.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
            ds = [d for d in chat.donations if d["t"] >= start]
            if chat.donation_ok is False:
                note = "\n(후원 구독이 안 돼요: 치지직 개발자 센터 앱에 '후원 조회' 권한을 넣고 다시 연결해 주세요.)"
            else:
                note = ""
            if not ds:
                return Outcome(True, "오늘 받은 후원이 아직 없어요." + note)
            total = sum(d["amount"] for d in ds)
            lines = [f"오늘 후원 {len(ds)}번, 모두 {total:,}원"] + [donation_line(d) for d in ds[-10:]]
            return Outcome(True, "\n".join(lines) + note)
        out = self._chat_view(list(chat.recent), op, "치지직")
        if not chat.recent and not chat.connected:
            out.text += " (지금 연결 안 됨)"
        return out

    def _chat_view(self, msgs: list, op: str, where: str) -> Outcome:
        """방송 채팅 공통: 자주 나온 질문 / 요약 / 최근."""
        from jarvis.remote.chzzk import faq

        if not msgs:
            return Outcome(True, f"아직 받은 {where} 채팅이 없어요.")
        if op == "faq":
            got = faq([m["text"] for m in msgs[-300:]])
            if not got:
                return Outcome(True, "질문 같은 채팅이 아직 없어요.")
            return Outcome(True, f"{where} 자주 나온 질문:\n" + "\n".join(f"{i}. {q} ({n}번)" for i, (q, n) in enumerate(got, 1)))
        if op == "summary":
            lang = self._part(Kind.LANGUAGE)
            body = "\n".join(f"{m['nick']}: {m['text']}" for m in msgs[-150:])
            if lang is None:
                return Outcome(True, "최근 채팅:\n" + "\n".join(body.splitlines()[-15:]), {"private": True})
            return Outcome(True, str(lang.call(mode="chat", text="방송 채팅을 세 줄로 요약해. 시청자들이 궁금해하거나 원하는 걸 먼저. 없는 내용은 쓰지 마.",
                                                context=f"[최근 {where} 채팅]\n" + body, private=True)), {"private": True})
        shown = msgs[-15:]
        self.last_chat_shown = (where, shown)   # '채팅 3번 가려줘'에서 씀 (램에만)
        return Outcome(True, f"최근 {where} 채팅 {len(shown)}개 (시청자 글이라 대화 기록에 안 남겨요):\n"
                       + "\n".join(f"{i}. {m['nick']}: {m['text']}" for i, m in enumerate(shown, 1)), {"private": True})

    def _chat_answers(self) -> Outcome:
        """시청자가 자주 묻는 질문에 답할 말 초안 (채팅에 보내지는 않음)."""
        from jarvis.remote.chzzk import faq

        msgs = []
        for src in (getattr(self.app, "chzzk", None), getattr(self.app, "youtube", None)):
            msgs += list(getattr(src, "recent", []) or [])
        got = faq([m["text"] for m in msgs[-400:]], top=3)
        if not got:
            return Outcome(True, "답할 만한 질문이 아직 채팅에 없어요.")
        lang = self._part(Kind.LANGUAGE)
        qs = "\n".join(f"{i}. {q}" for i, (q, _) in enumerate(got, 1))
        if lang is None:
            return Outcome(True, "자주 나온 질문 (답 초안은 언어 모델이 없어서 못 만들었어요):\n" + qs)
        facts = []
        for q, _ in got:
            facts += list(self.memory.facts(q, k=3))
        ctx = "[시청자 질문]\n" + qs + ("\n[정결 님에 대해 아는 것]\n" + "\n".join(dict.fromkeys(facts)) if facts else "")
        out = str(lang.call(mode="chat", private=True, context=ctx,
                            text="방송인 정결 님이 채팅에 쓸 짧은 답 초안을 질문마다 한 줄씩 써. 아는 것에 없는 사실은 지어내지 말고 "
                                 "'(정결 님이 채워 주세요)'로 남겨. 번호를 질문과 맞춰."))
        return Outcome(True, "자주 나온 질문과 답 초안이에요. 채팅에 보내지는 않았어요.\n" + qs + "\n\n" + out)

    def _do_youtube_chat(self, a, u, text) -> Outcome:
        from jarvis.mind.understand import youtube_args

        if not a.get("op"):
            a = youtube_args(text)
        op = a["op"]
        app = self.app
        yt = getattr(app, "youtube", None)
        if op == "start":
            try:
                yt = app.youtube_chat()
                vid = yt.start(a.get("video", ""))
            except Exception as e:
                return Outcome(False, f"유튜브 라이브 채팅을 못 붙였어요: {e}")
            return Outcome(True, f"유튜브 라이브 채팅을 받기 시작했어요 (영상 {vid}). 쿼터를 아끼려고 15초마다 가져와요.")
        if yt is None:
            return Outcome(False, "유튜브 라이브 채팅을 아직 안 받고 있어요. '유튜브 채팅 받아줘'라고 해 주세요.")
        if op == "stop":
            yt.stop()
            return Outcome(True, "유튜브 채팅 받기를 멈췄어요.")
        if op == "superchats":
            ss = list(yt.superchats)
            if not ss:
                return Outcome(True, "받은 슈퍼챗이 아직 없어요.")
            return Outcome(True, f"슈퍼챗 {len(ss)}개:\n" + "\n".join(f"💰 {s['nick']} {s['amount']}" + (f": {s['text']}" if s['text'] else "") for s in ss[-10:]))
        return self._chat_view(list(yt.recent), op, "유튜브")

    def _do_discord(self, a, u, text) -> Outcome:
        bridge = getattr(self.app, "discord", None)
        if bridge is None:
            return Outcome(False, "디스코드가 연결되어 있지 않아요. `연결.bat` > 디스코드에서 봇을 연결해 주세요.")
        if a.get("op") == "status":
            return Outcome(True, "디스코드 봇: " + ("연결됨" if bridge.client and bridge.client.is_ready() else f"연결 안 됨 {bridge.last_error}"))
        from jarvis.remote.discord_bot import line

        msgs = list(bridge.recent)
        if not msgs:
            return Outcome(True, "알릴 만한 새 디스코드 메시지가 아직 없어요.")
        return Outcome(True, "\n".join(line(m) for m in msgs[-10:]))

    # --- 방송 하이라이트 ------------------------------------------------------
    def _do_highlight(self, a, u, text) -> Outcome:
        """'지금 하이라이트': 그 순간의 녹화·방송 시각(OBS)과 메모를 남기고, 날짜별 txt 파일에도 한 줄 적는다 (편집할 때 쓰게)."""
        from datetime import datetime as dt_
        from pathlib import Path as P_

        from jarvis.mind.understand import highlight_args

        if not a.get("op"):
            a = highlight_args(text)
        folder = P_(self.data_dir or ".") / "highlights"
        if a["op"] == "clip":
            return self._highlight_clips(folder, int(a.get("day") or 0), bool(a.get("vertical")))
        if a["op"] == "list":
            day = dt_.now().strftime("%Y-%m-%d")
            f = folder / f"{day}.txt"
            if not f.exists():
                return Outcome(True, "오늘 표시한 하이라이트가 없어요.")
            lines = f.read_text(encoding="utf-8").splitlines()
            return Outcome(True, f"오늘 하이라이트 {len(lines)}개 (파일: {f}):\n" + "\n".join(lines[-20:]))
        rec = stream = ""
        obs = self._part(Kind.STREAM)
        if obs is not None:
            try:
                st = obs.call(op="status")
                rec = st.get("record_time", "")[:8] if st.get("recording") else ""
                stream = st.get("stream_time", "")[:8] if st.get("streaming") else ""
            except Exception as e:
                log.info("하이라이트: OBS 시각 못 읽음 %s", e)
        now = dt_.now()
        note = str(a.get("note", "")).strip()
        parts = [now.strftime("%H:%M:%S")]
        if stream:
            parts.append(f"방송 {stream}")
        if rec:
            parts.append(f"녹화 {rec}")
        line = " | ".join(parts) + (f" | {note}" if note else "")
        folder.mkdir(parents=True, exist_ok=True)
        with open(folder / f"{now:%Y-%m-%d}.txt", "a", encoding="utf-8") as fh:
            fh.write(line + "\n")
        self.memory.add("highlight", line, meta={"stream": stream, "record": rec, "note": note})
        where = f"녹화 {rec}" if rec else (f"방송 {stream}" if stream else "지금 시각 (OBS 녹화·방송 시각은 못 읽음)")
        return Outcome(True, f"하이라이트 표시했어요: {where}" + (f" - {note}" if note else ""))

    def _record_dir(self):
        """녹화 폴더: 설정 > OBS 에 물어보기 > 내 동영상 폴더."""
        import os
        from pathlib import Path as P_

        c = self.app.cfg.connect
        if c.record_dir:
            return P_(c.record_dir), "설정"
        obs = self._part(Kind.STREAM)
        if obs is not None:
            try:
                d = obs.call(op="record_dir").get("dir")
                if d:
                    return P_(d), "OBS"
            except Exception as e:
                log.info("OBS 녹화 폴더 못 읽음: %s", e)
        return P_(os.environ.get("USERPROFILE", P_.home())) / "Videos", "내 동영상 폴더"

    def _highlight_clips(self, folder, days_ago: int, vertical: bool = False) -> Outcome:
        from datetime import datetime as dt_
        from datetime import timedelta as td_

        from jarvis.mind.clips import make_clips

        day = (dt_.now() - td_(days=days_ago)).strftime("%Y-%m-%d")
        f = folder / f"{day}.txt"
        if not f.exists():
            return Outcome(False, f"{day} 에 표시한 하이라이트가 없어요.")
        rec_dir, where = self._record_dir()
        c = self.app.cfg.connect
        if vertical:
            r = make_clips(f, rec_dir, before=c.clip_before, after=c.clip_after, vertical=True)
        else:
            r = make_clips(f, rec_dir, before=c.clip_before, after=c.clip_after)
        if r.get("error"):
            return Outcome(False, r["error"])
        kind = "세로 쇼츠" if vertical else "하이라이트 클립"
        lines = [f"{kind} {len(r['made'])}개를 만들었어요 ({r['dir']})." if r["made"] else f"{kind}을 하나도 못 만들었어요."]
        lines += [f"- {t}: {why}" for t, why in r["skipped"]]
        if r["skipped"] and any("못 찾" in w for _, w in r["skipped"]):
            lines.append(f"녹화 폴더는 {where}에서 정한 {rec_dir} 로 봤어요. 다르면 설정 [connect] record_dir 에 넣어 주세요.")
        if vertical:
            lines.append(f"가운데를 세로(1080x1920)로 잘랐어요. 화면 가장자리에 있던 것은 잘려요." + (f" 인코더: {r['encoder']}" if r.get("encoder") else ""))
        else:
            lines.append("다시 인코딩하지 않고 잘라서, 시작이 몇 초 앞당겨질 수 있어요.")
        return Outcome(bool(r["made"]), "\n".join(lines))

    open_url = None   # 시험용 (webbrowser.open 대신)
    net_connect = None   # 시험용
    shutdown_run = None  # 시험용

    # --- 메모 ----------------------------------------------------------------
    def _do_memo(self, a, u, text) -> Outcome:
        """'메모해줘: ...', '메모 보여줘', '메모에서 장비 찾아줘'. notes/년-월.md 에 시각과 함께 한 줄씩 (지우지 않음)."""
        from datetime import datetime as dt_
        from pathlib import Path as P_

        d = P_(self.data_dir or ".") / "notes"
        op = a.get("op", "add")
        if op == "add":
            body = str(a.get("text") or "").strip()
            if not body:
                return Outcome(False, "무엇을 메모할지 말해 주세요. 예: 메모해줘: 내일 장비 점검")
            d.mkdir(parents=True, exist_ok=True)
            now = dt_.now()
            with open(d / f"{now:%Y-%m}.md", "a", encoding="utf-8") as fh:
                fh.write(f"- {now:%Y-%m-%d %H:%M} {body}\n")
            return Outcome(True, f"메모했어요: {body}")
        lines, where = [], []
        for f in sorted(d.glob("*.md")) if d.exists() else []:
            for i, x in enumerate(f.read_text(encoding="utf-8").splitlines()):
                if x.startswith("- ") and not x.startswith("- (뺀 메모)"):
                    lines.append(x)
                    where.append((f, i))
        if op == "drop":
            shown = lines[-15:]
            n = int(a.get("number", 0) or 0)
            if a.get("all"):
                pick = list(range(len(lines)))
                if pick and not self.gate.allow("memo_drop_all", f"메모 {len(pick)}개를 모두 뺄까요? (파일에는 '뺀 메모'로 남아요)"):
                    return Outcome(False, "알겠어요, 그대로 둘게요.")
            elif n == -1 and lines:   # '방금 메모 지워': 마지막 메모 (전에는 '0번 메모가 없어요')
                pick = [len(lines) - 1]
            elif 1 <= n <= len(shown):
                pick = [len(lines) - len(shown) + n - 1]
            elif not lines:
                return Outcome(False, "뺄 메모가 없어요.")
            else:
                return Outcome(False, f"{n}번 메모가 없어요. '메모 보여줘'로 번호를 확인해 주세요.")
            if not pick:
                return Outcome(False, "뺄 메모가 없어요.")
            by_file = {}
            for k in pick:
                by_file.setdefault(where[k][0], []).append(where[k][1])
            for f, idxs in by_file.items():
                rows = f.read_text(encoding="utf-8").splitlines()
                for i in idxs:
                    rows[i] = "- (뺀 메모) " + rows[i][2:]
                f.write_text("\n".join(rows) + "\n", encoding="utf-8")
            return Outcome(True, f"메모 {len(pick)}개를 뺐어요 (파일에는 '뺀 메모'로 남겨 둬요)" + (f": {lines[pick[0]][2:]}" if len(pick) == 1 else "."))
        if op == "find":
            words = [w for w in str(a.get("query") or "").split() if w]
            hit = [x for x in lines if all(w.lower() in x.lower() for w in words)]
            if not hit:
                return Outcome(True, f"'{' '.join(words)}' 가 들어간 메모가 없어요.")
            return Outcome(True, f"찾은 메모 {len(hit)}개:\n" + "\n".join(hit[-15:]))
        if not lines:
            return Outcome(True, "아직 메모가 없어요.")
        return Outcome(True, f"최근 메모 (모두 {len(lines)}개, '2번 메모 지워줘'로 빼기):\n" + "\n".join(f"{i}. {x[2:]}" for i, x in enumerate(lines[-15:], 1)))

    # --- 날짜 계산 -------------------------------------------------------------
    def _do_date_calc(self, a, u, text) -> Outcome:
        from jarvis.mind.datecalc import answer

        if a.get("fact"):   # '내 생일까지 며칠': 정결 님이 기억시킨 날짜로만 셈
            from datetime import date as d_

            who, what = str(a.get("who") or ""), str(a["fact"])
            for f in self.memory.facts(what, k=10):
                if what not in f or (who and who not in f) or (not who and re.search(r"(엄마|아빠|형|누나|언니|오빠|동생|친구|님)", f.split(what)[0])):
                    continue
                m = re.search(r"(\d{1,2})\s*월\s*(\d{1,2})\s*일", f)
                if not m:
                    continue
                today = d_.today()
                try:
                    nxt = d_(today.year, int(m.group(1)), int(m.group(2)))
                    if nxt < today:
                        nxt = d_(today.year + 1, nxt.month, nxt.day)
                except ValueError:
                    continue
                n = (nxt - today).days
                label = f"{who} {what}".strip() if who else f"정결 님 {what}"
                if n == 0:
                    return Outcome(True, f"오늘이 {label}이에요! (기억한 말: {f})")
                return Outcome(True, f"{label}({nxt.month}월 {nxt.day}일)까지 {n}일 남았어요 (D-{n}, 기억한 말: {f}).")
            who_txt = f"{who} " if who else "내 "
            return Outcome(False, f"{who_txt}{what} 날짜를 기억하는 게 없어요. '{who_txt}{what}은 3월 5일이야 기억해'처럼 알려 주세요.")
        out = answer(text)
        return Outcome(bool(out), out or "어떤 날짜를 계산할지 못 알아들었어요. 예: 크리스마스까지 며칠 남았어")

    # --- 일정 빈 시간 -----------------------------------------------------------
    def _do_free_time(self, a, u, text) -> Outcome:
        """'내일 빈 시간 언제야': 그날 일정 사이의 30분 넘는 빈 시간 (기본 9시~24시)."""
        from datetime import datetime as dt_
        from datetime import timedelta as td_

        from jarvis.mind.when import day_range, ko_day, parse_when

        cal = self._part(Kind.CALENDAR)
        if cal is None:
            return Outcome(False, "연결된 일정이 없어요. `연결.bat` 2번에서 일정을 연결해 주세요.")
        w0 = parse_when(text)
        now_q = bool(re.match(r"^(나\s*)?(지금|현재)\s*(회의|일정|약속|미팅)", text.strip()))   # '지금 회의 중이야?'
        if now_q or (w0 is not None and w0.has_time and w0.start is not None):   # '3시에 시간 돼?', '내일 3시 비어있어?': 그 시각부터 한 시간만 봄
            s0 = (dt_.now() if now_q else w0.start).replace(second=0, microsecond=0)
            e0 = s0 + (td_(minutes=1) if now_q else td_(hours=1))
            try:
                evs = cal.call(op="events", start=s0 - td_(hours=12), end=e0 + td_(hours=12))["items"]
            except Exception as e:
                return Outcome(False, f"일정을 못 읽었어요: {e}")
            hit = [e for e in evs if not e.get("all_day")
                   and dt_.fromisoformat(e["start"]).replace(tzinfo=None) < e0 and dt_.fromisoformat(e["end"]).replace(tzinfo=None) > s0]
            when = f"{ko_day(s0)} {s0:%H:%M}~{e0:%H:%M}"
            if now_q:
                return Outcome(True, "지금은 일정이 없어요." if not hit else "지금 일정 중이에요: " + ", ".join(
                    f"{e.get('title', '')} ({dt_.fromisoformat(e['end']).replace(tzinfo=None):%H:%M}까지)" for e in hit))
            if not hit:
                return Outcome(True, f"{when}은 비어 있어요.")
            return Outcome(True, f"{when}에는 일정이 있어요: " + ", ".join(
                f"{dt_.fromisoformat(e['start']).replace(tzinfo=None):%H:%M}~{dt_.fromisoformat(e['end']).replace(tzinfo=None):%H:%M} {e.get('title', '')}" for e in hit))
        start, end = day_range(w0)
        # '내일 오후 비어 있어?' 처럼 때를 말하면 그때만 봄 (기본 9시~24시)
        part = next(((k, h0, h1) for k, h0, h1 in (("오전", 9, 12), ("아침", 7, 12), ("오후", 12, 18), ("저녁", 18, 24), ("밤", 20, 24))
                     if k in text), None)
        h_lo, h_hi = (part[1], part[2]) if part else (9, 24)
        days = []
        d = start
        while d < end and len(days) < 7:
            days.append(d)
            d += td_(days=1)
        now = dt_.now()
        lines = []
        for d0 in days:
            lo = d0.replace(hour=h_lo)
            hi = d0.replace(hour=23, minute=59) if h_hi >= 24 else d0.replace(hour=h_hi)
            if d0.date() == now.date():
                lo = max(lo, now.replace(second=0, microsecond=0))
            try:
                evs = cal.call(op="events", start=d0, end=d0 + td_(days=1))["items"]
            except Exception as e:
                return Outcome(False, f"일정을 못 읽었어요: {e}")
            busy = []
            for e in evs:
                if e.get("all_day"):
                    continue
                s, f = dt_.fromisoformat(e["start"]).replace(tzinfo=None), dt_.fromisoformat(e["end"]).replace(tzinfo=None)
                busy.append((s, f))
            free, cur = [], lo
            for s, f in sorted(busy):
                if s - cur >= td_(minutes=30):
                    free.append((cur, s))
                cur = max(cur, f)
            if hi - cur >= td_(minutes=30):
                free.append((cur, hi))
            allday = [e["title"] for e in evs if e.get("all_day")]
            txt = ", ".join(f"{a_:%H:%M}~{b_:%H:%M}" for a_, b_ in free) or "빈 시간 없음"
            lines.append(f"- {ko_day(d0)}: {txt}" + (f" (종일 일정: {', '.join(allday)})" if allday else ""))
        span = f"{part[0]} {h_lo}시~{h_hi}시" if part else "9시~24시"
        return Outcome(True, f"일정 사이 30분 넘게 빈 시간이에요 ({span} 기준):\n" + "\n".join(lines))

    # --- 웹페이지 바뀜 알림 -------------------------------------------------------
    def _do_pagewatch(self, a, u, text) -> Outcome:
        from jarvis.mind import pagewatch as pw

        op = a.get("op", "add")
        if op == "list":
            items = pw.load(self.data_dir)
            if not items:
                return Outcome(True, "지켜보는 페이지가 없어요.")
            return Outcome(True, "지켜보는 페이지:\n" + "\n".join(f"- {w.get('title') or w['url']} ({w['hours']:g}시간마다, 바뀐 횟수 {w.get('changes', 0)})" for w in items))
        url = a.get("url", "")
        if op == "stop":
            items = pw.load(self.data_dir)
            keep = [w for w in items if url and w["url"] != url] if url else []
            if len(keep) == len(items):
                return Outcome(False, "그 주소를 지켜보고 있지 않아요.")
            pw.save(self.data_dir, keep)
            return Outcome(True, "그만 지켜볼게요.")
        if not url:
            return Outcome(False, "지켜볼 페이지 주소를 같이 말해 주세요. 예: https://... 바뀌면 알려줘")
        reader = self._part(Kind.READ)
        if reader is None:
            return Outcome(False, "웹페이지를 읽는 부품이 없어요 (pip install jarvis-open[web]).")
        try:
            r = reader.call(url=url, max_chars=20000)
        except Exception as e:
            return Outcome(False, f"그 페이지를 못 읽었어요: {e}")
        w = pw.add(self.data_dir, url, r.get("text", ""), float(a.get("hours") or 3), r.get("title", ""))
        return Outcome(True, f"'{w['title'] or url}' 를 {w['hours']:g}시간마다 한 번 확인해서 바뀌면 알려 드릴게요. "
                             "자비스가 켜져 있을 때만 확인해요. '페이지 감시 목록'으로 볼 수 있어요.")

    # --- QR 코드 ---------------------------------------------------------------
    clipboard_writer = None   # 시험용

    def _do_qr(self, a, u, text) -> Outcome:
        """'https://... QR 코드 만들어줘', '클립보드 주소 QR 코드로 만들어줘'. qr/ 폴더에 png."""
        from datetime import datetime as dt_
        from pathlib import Path as P_

        from jarvis.core.clipboard import read_text

        data = a.get("data") or ""
        if not data and a.get("clipboard"):
            data = (self.clipboard_reader or read_text)().strip()
        if not data:
            return Outcome(False, "무엇을 QR 코드로 만들지 말해 주세요. 예: https://chzzk.naver.com/... QR 코드 만들어줘")
        if len(data) > 1000:
            return Outcome(False, "너무 길어서 QR 코드로 만들기 어려워요 (1000자까지).")
        try:
            import qrcode
        except ImportError:
            return Outcome(False, "QR 코드 부품(qrcode)이 없어요. install.ps1 을 다시 실행해 주세요.")
        d = P_(self.data_dir or ".") / "qr"
        d.mkdir(parents=True, exist_ok=True)
        out = d / f"QR {dt_.now():%Y-%m-%d %H-%M-%S}.png"
        qrcode.make(data).save(out)
        return Outcome(True, f"QR 코드를 만들었어요: {out}\n담긴 내용: {data[:120]}")

    # --- 스팀 게임 -----------------------------------------------------------
    steam_opener = None
    steam_root = None

    def _do_steam(self, a, u, text) -> Outcome:
        from jarvis.mind import steam

        root = self.steam_root or steam.steam_root()
        if root is None:
            return Outcome(False, "스팀이 깔린 곳을 못 찾았어요. 스팀이 설치돼 있는지 확인해 주세요.")
        gs = steam.games(root)
        if a.get("op") == "list" or not gs:
            if not gs:
                return Outcome(False, f"스팀 게임을 못 찾았어요 ({root} 의 steamapps 에 설치된 게임이 없어요).")
            return Outcome(True, f"스팀에 깔린 게임 {len(gs)}개: " + ", ".join(g["name"] for g in gs[:30])
                           + (f" 외 {len(gs) - 30}개" if len(gs) > 30 else ""))
        name = str(a.get("name") or "").strip()
        if not name:
            return Outcome(False, "어떤 게임을 켤지 말해 주세요. 예: 스팀에서 배그 켜줘 ('스팀 게임 목록'으로 깔린 게임을 볼 수 있어요)")
        hits = steam.find(gs, name)
        if not hits:
            return Outcome(False, f"'{name}' 와 맞는 스팀 게임이 없어요. 깔린 게임: " + ", ".join(g["name"] for g in gs[:15]))
        if len(hits) > 1:
            return Outcome(False, f"'{name}' 와 맞는 게임이 여러 개예요: " + ", ".join(g["name"] for g in hits[:8])
                           + ". 이름을 더 정확히 말해 주세요.")
        g = hits[0]
        if not self.gate.allow("steam_run", f"스팀으로 {g['name']} 를 켤게요"):
            return Outcome(False, "알겠어요, 켜지 않았어요.")
        try:
            steam.launch(g["appid"], self.steam_opener)
        except Exception as e:
            return Outcome(False, f"{g['name']} 를 켜지 못했어요: {e}")
        return Outcome(True, f"스팀에 {g['name']} 실행을 보냈어요. 업데이트가 있으면 스팀이 먼저 받을 수 있어요.")

    # --- 다운로드 끝 알림 ---------------------------------------------------
    def _do_downloads(self, a, u, text) -> Outcome:
        from jarvis.mind.dlwatch import DownloadWatch
        from jarvis.mind.organize import downloads_dir

        w = getattr(self.app, "dlwatch", None)
        if w is None:
            w = self.app.dlwatch = DownloadWatch()
        if a.get("op") == "stop":
            return Outcome(True, w.stop())
        folder = getattr(self.app.cfg.connect, "downloads_dir", "") or str(downloads_dir())
        msg = w.start(_Path(folder))
        if a.get("then") and w.active:
            msg += f" 다 받으면 알려만 드리고 '{a['then']}'은(는) 하지 않아요 (그때 직접 말씀해 주세요)."
        if w.active and getattr(self.app, "livewatch", None) is None:
            msg += " (자비스가 알아서 살피기가 꺼져 있어서 알림이 늦거나 안 올 수 있어요)"
        return Outcome(w.active, msg)

    # --- 창 배치 --------------------------------------------------------------
    win_backend = None

    def _do_window_layout(self, a, u, text) -> Outcome:
        from jarvis.core import winlayout

        d = _Path(self.data_dir or ".")
        name = str(a.get("name") or "기본")
        if a.get("op") == "list":
            ns = winlayout.names(d)
            return Outcome(True, ("저장한 창 배치: " + ", ".join(ns)) if ns else "저장한 창 배치가 없어요. '방송용 창 배치 저장해줘'처럼 말해 주세요.")
        be = self.win_backend or winlayout.backend()
        if be is None:
            return Outcome(False, "창 배치는 윈도우에서만 할 수 있어요.")
        if a.get("op") == "save":
            return Outcome(True, winlayout.save(d, name, be))
        if name not in winlayout.names(d):
            ns = winlayout.names(d)
            return Outcome(False, f"'{name}' 창 배치가 없어요." + (f" 저장한 것: {', '.join(ns)}" if ns else ""))
        moves, missing = winlayout.plan(d, name, be)
        tail = f" 안 켜져 있는 프로그램: {', '.join(missing)}" if missing else ""
        if not moves:
            return Outcome(True, f"'{name}' 창 배치 그대로예요." + tail)
        if not self.gate.allow("window_place", f"창 {len(moves)}개를 '{name}' 배치 자리로 옮길게요"):
            return Outcome(False, "알겠어요, 옮기지 않았어요.")
        ok = sum(1 for h, place, _ in moves if be.place(h, place))
        return Outcome(ok > 0, f"창 {ok}개를 '{name}' 배치로 옮겼어요." + (f" {len(moves) - ok}개는 못 옮겼어요 (관리자 권한 프로그램일 수 있어요)." if ok < len(moves) else "") + tail)

    # --- 파일 도구 ------------------------------------------------------------
    def _known_dir(self, where: str):
        """'바탕화면', '사진', 'D:\\녹화', 'D 드라이브' -> 폴더 경로 (없으면 None)."""
        from pathlib import Path as P_

        w = where.replace(" ", "")
        m = re.fullmatch(r"([A-Za-z])드라이브", w)
        if m:
            return P_(f"{m.group(1).upper()}:\\")
        if re.match(r"[A-Za-z]:\\", where):
            return P_(where)
        sub_ = {"바탕화면": "Desktop", "문서": "Documents", "내문서": "Documents", "다운로드": "Downloads", "사진": "Pictures", "음악": "Music",
                "동영상": "Videos", "비디오": "Videos"}.get(w)
        if sub_ is None:
            return None
        if sub_ == "Downloads" and getattr(self.app.cfg.connect, "downloads_dir", ""):
            return P_(self.app.cfg.connect.downloads_dir)
        base = P_(getattr(self, "home_dir", None) or P_.home())
        return next((c for c in (base / sub_, base / "OneDrive" / sub_) if c.is_dir()), base / sub_)

    def _mkdir_or_size(self, op: str, a: dict) -> Outcome:
        """새 폴더 만들기 (만들기만: 있는 것은 건드리지 않음), 폴더 크기 보기."""
        import os as os_

        d = self._known_dir(str(a.get("where") or ""))
        if d is None or not d.is_dir():
            return Outcome(False, f"'{a.get('where')}' 폴더를 못 찾았어요.")
        if op == "dirsize":
            total, n, t0, cut = 0, 0, time.time(), False
            for root, dirs, files in os_.walk(d, followlinks=False):
                for f in files:
                    try:
                        total += os_.lstat(os_.path.join(root, f)).st_size
                        n += 1
                    except OSError:
                        pass
                if n > 300000 or time.time() - t0 > 20:
                    cut = True
                    break
            gb = total / 1024 ** 3
            size = f"{gb:.1f}GB" if gb >= 1 else f"{total / 1024 ** 2:.0f}MB"
            return Outcome(True, f"{d} : {size} (파일 {n:,}개)" + (" (너무 많아서 중간까지만 셌어요)" if cut else ""))
        name = str(a.get("name") or "").strip() or "새 폴더"
        if re.search(r'[<>:"/\\|?*\x00-\x1f]', name) or name.rstrip(" .") != name or name in (".", "..") \
                or re.fullmatch(r"(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\..*)?", name, re.I) or len(name) > 120:
            return Outcome(False, f"'{name}'은(는) 윈도우 폴더 이름으로 쓸 수 없어요 (< > : \" / \\ | ? * 와 끝의 점·빈칸, CON 같은 이름은 안 돼요).")
        target = d / name
        if target.exists():
            if a.get("name"):
                return Outcome(False, f"'{name}' 폴더가 이미 있어요: {target} (아무것도 바꾸지 않았어요).")
            k = 2
            while (d / f"새 폴더 ({k})").exists() and k < 100:
                k += 1
            target = d / f"새 폴더 ({k})"   # 탐색기처럼 '새 폴더 (2)'
        try:
            target.mkdir()
        except OSError as e:
            return Outcome(False, f"폴더를 못 만들었어요: {e}")
        return Outcome(True, f"폴더를 만들었어요: {target}" + (" (어디에 만들지 말씀이 없어서 바탕 화면에 만들었어요)" if a.get("default_where") else ""))

    def _do_files(self, a, u, text) -> Outcome:
        from jarvis.mind import filetools as ft

        op, path = a.get("op"), str(a.get("path") or "")
        if a.get("find") and path:
            p, why = self._find_named_file(path)
            if p is None:
                return Outcome(False, why)
            path = str(p)
        if op == "resize" and not path:   # '가로 1280으로 줄여줘': 방금 다룬 사진
            path = str(getattr(self, "last_file", "") or "") or (str(self.last_files[0]) if len(self.last_files) == 1 else "")
            if not path:
                return Outcome(False, "어느 사진을 줄일지 말해 주세요. 예: '썸네일.png 가로 1280으로 줄여줘'")
        if op == "resize":
            self.last_file = path
        if op in ("mkdir", "dirsize"):
            return self._mkdir_or_size(op, a)
        if op == "recent_downloads":   # 다운로드 폴더의 새 파일 10개 (이름·크기·받은 때). 보기만
            from datetime import datetime as dt_
            from pathlib import Path as P_

            from jarvis.mind.organize import downloads_dir

            d = P_(getattr(self.app.cfg.connect, "downloads_dir", "") or str(downloads_dir()))
            fname = "다운로드"
            if a.get("folder") in ("desktop", "documents"):   # '바탕화면에 뭐 있어', '문서 폴더에 뭐 있어'
                sub_ = "Desktop" if a["folder"] == "desktop" else "Documents"
                fname = "바탕 화면" if a["folder"] == "desktop" else "문서"
                base = P_(getattr(self, "home_dir", None) or P_.home())
                d = next((c for c in (base / sub_, base / "OneDrive" / sub_, base / "OneDrive" / fname) if c.is_dir()), base / sub_)
            if a.get("folder") == "all":   # '어제 만든 파일': 바탕 화면·문서·다운로드에서 (하위 폴더는 안 봄)
                base = P_(getattr(self, "home_dir", None) or P_.home())
                dirs = [c for c in (base / "Desktop", base / "Documents", base / "OneDrive" / "Desktop", base / "OneDrive" / "Documents", d) if c.is_dir()]
                day = int(a.get("day", -1))
                start = dt_.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp() - max(day, 0) * 86400
                end = start + 86400 if day >= 0 else float("inf")
                if day < 0:
                    start = dt_.now().timestamp() - 3 * 86400
                got = sorted((f for c in dirs for f in c.iterdir() if f.is_file() and not f.name.startswith(".") and start <= f.stat().st_mtime < end),
                             key=lambda f: f.stat().st_mtime, reverse=True)[:10]
                when = {0: "오늘", 1: "어제"}.get(day, "최근 3일")
                if not got:
                    return Outcome(True, f"{when} 바뀐 파일이 바탕 화면·문서·다운로드 폴더에 없어요 (하위 폴더는 안 봤어요).")
                return Outcome(True, f"{when} 바뀐 파일 (바탕 화면·문서·다운로드, 최근 것부터)\n" + "\n".join(
                    f"{i}. {f.name} ({f.parent.name}, {dt_.fromtimestamp(f.stat().st_mtime):%m-%d %H:%M})" for i, f in enumerate(got, 1)))
            if not d.is_dir():
                return Outcome(False, f"{fname} 폴더를 못 찾았어요 ({d}).")
            files = sorted((f for f in d.iterdir() if f.is_file() and not f.name.startswith(".")), key=lambda f: f.stat().st_mtime, reverse=True)[:10]
            if not files:
                return Outcome(True, f"{fname} 폴더에 파일이 없어요.")
            if a.get("open"):   # '최근에 받은 파일 열어줘': 실행 파일이 아닌 것 중 가장 새 것
                from jarvis.mind.mailattach import RISKY_EXT

                f0 = files[0]
                if f0.suffix.lower() in RISKY_EXT:
                    return Outcome(False, f"가장 최근 파일 '{f0.name}'은(는) 실행 파일이라 자비스가 열지 않아요. 믿을 수 있는 파일이면 직접 열어 주세요.")
                if not self.gate.allow("open_file", f"파일 열기: {f0}"):
                    return Outcome(False, "알겠어요.")
                opener = getattr(self, "file_opener", None) or getattr(__import__("os"), "startfile", None)
                if opener is None:
                    return Outcome(False, "파일 열기는 윈도우에서만 돼요.")
                opener(str(f0))
                return Outcome(True, f"'{f0.name}'을(를) 열었어요.")
            def size(n):
                return f"{n / 1024 ** 3:.1f}GB" if n >= 1024 ** 3 else (f"{n / 1024 ** 2:.1f}MB" if n >= 1024 ** 2 else f"{max(1, n // 1024)}KB")
            return Outcome(True, f"{fname} 폴더 새 파일 (최근 것부터)\n" + "\n".join(
                f"{i}. {f.name} ({size(f.stat().st_size)}, {dt_.fromtimestamp(f.stat().st_mtime):%m-%d %H:%M})" for i, f in enumerate(files, 1)))
        if op in ("big", "dupes"):
            if path == "downloads":
                from jarvis.mind.organize import downloads_dir

                path = getattr(self.app.cfg.connect, "downloads_dir", "") or str(downloads_dir())
            if not path:
                return Outcome(False, "어느 폴더에서 찾을지 말해 주세요. 예: D 드라이브에서 큰 파일 찾아줘, D:\\녹화에서 같은 파일 찾아줘")
            root = _Path(path)
            if not root.is_dir():
                return Outcome(False, f"폴더가 없어요: {root}")
            if op == "big":
                top, cut, count = ft.big_files(root)
                if not top:
                    return Outcome(True, f"{root} 에 파일이 없어요.")
                lines = [f"{i}. {ft.size_text(sz)}  {p}" for i, (sz, p) in enumerate(top, 1)]
                tail = f"\n시간이 오래 걸려서 {count:,}개까지만 봤어요." if cut else f"\n파일 {count:,}개를 봤어요."
                return Outcome(True, f"{root} 에서 큰 파일:\n" + "\n".join(lines) + tail + " 지우지는 않았어요.")
            groups, cut = ft.duplicates(root)
            if not groups:
                return Outcome(True, f"{root} 에서 내용이 똑같은 파일을 못 찾았어요." + (" (시간이 오래 걸려서 일부만 봤어요)" if cut else ""))
            waste = sum(g[0].stat().st_size * (len(g) - 1) for g in groups)
            lines = []
            for i, g in enumerate(groups[:8], 1):
                lines.append(f"{i}. {ft.size_text(g[0].stat().st_size)} x {len(g)}개: " + " / ".join(str(p) for p in g[:4])
                             + (f" 외 {len(g) - 4}개" if len(g) > 4 else ""))
            return Outcome(True, f"{root} 에서 내용이 똑같은 파일 {len(groups)}묶음 (하나만 두면 {ft.size_text(waste)} 아낄 수 있어요):\n"
                           + "\n".join(lines) + ("\n시간이 오래 걸려서 일부만 봤어요." if cut else "")
                           + "\n지우지는 않았어요. 어느 쪽을 지울지는 직접 골라 주세요.")
        try:
            if op == "zip":
                out, n = ft.zip_path(_Path(path))
                return Outcome(True, f"압축했어요: {out} (파일 {n}개, {ft.size_text(out.stat().st_size)}). 원본은 그대로예요.")
            if op == "unzip":
                dest, n, skipped = ft.unzip(_Path(path))
                msg = f"{dest} 폴더에 풀었어요 (파일 {n}개)."
                if skipped:
                    msg += f" 폴더 밖으로 나가는 이름이라 {len(skipped)}개는 건너뛰었어요: " + ", ".join(skipped[:3])
                return Outcome(True, msg)
            if op == "resize":
                out, info = ft.resize(_Path(path), a.get("percent"), a.get("width"))
                return Outcome(True, f"새 파일로 줄였어요: {out} ({info}). 원본은 그대로예요.")
        except (OSError, ValueError, RuntimeError, __import__("zipfile").BadZipFile) as e:
            return Outcome(False, f"하지 못했어요: {e}")
        return Outcome(False, "무엇을 할지 모르겠어요.")

    # --- 화면 녹화 · 한 주 정리 -------------------------------------------------
    monitor_off = None
    sleep_run = None
    screen_recorder = None

    def _do_screen_record(self, a, u, text) -> Outcome:
        import sys as sys_

        from jarvis.mind.screenrec import ScreenRecorder

        if a.get("op") in ("where", "open_last"):   # 화면 녹화는 자비스 폴더 안 screen_recordings 에 저장 (screenrec.py)
            folder = _Path(self.data_dir or ".") / "screen_recordings"
            files = sorted(folder.glob("*.mp4"), key=lambda p: p.stat().st_mtime) if folder.is_dir() else []
            if a["op"] == "where" or not files:
                return Outcome(True, f"화면 녹화는 {folder} 에 저장해요." + (f" 마지막 파일: {files[-1].name}" if files else " 아직 녹화한 파일이 없어요."))
            if not self.gate.allow("open_file", f"파일 열기: {files[-1]}"):
                return Outcome(False, "알겠어요.")
            opener = getattr(self, "file_opener", None) or getattr(__import__("os"), "startfile", None)
            if opener is None:
                return Outcome(False, "파일 열기는 윈도우에서만 돼요.")
            opener(str(files[-1]))
            return Outcome(True, f"'{files[-1].name}'을(를) 열었어요.")
        rec = self.screen_recorder
        if rec is None:
            if sys_.platform != "win32":
                return Outcome(False, "화면 녹화는 윈도우에서만 할 수 있어요.")
            rec = self.screen_recorder = ScreenRecorder()
        if a.get("op") == "stop":
            return Outcome(True, rec.stop())
        secs = int(a.get("seconds") or 30)
        if not self.gate.allow("screen_record_start", f"화면을 {secs}초 녹화할게요 (내 PC 에만 저장)"):
            return Outcome(False, "알겠어요, 녹화하지 않았어요.")
        folder = _Path(self.data_dir or ".") / "screen_recordings"
        notify = getattr(self.app, "_notify", None) or (lambda m: log.info("%s", m))
        return Outcome(True, rec.start(folder, secs, notify))

    def _do_weekly(self, a, u, text) -> Outcome:
        from jarvis.mind.weekly import weekly

        return Outcome(True, weekly(self.app))

    # --- 방송 일정표 그림 · 뽑기 --------------------------------------------------
    def _do_schedule_image(self, a, u, text) -> Outcome:
        from datetime import datetime as dt_
        from datetime import timedelta as td_

        from jarvis.mind import schedimg

        cal = self._part(Kind.CALENDAR)
        if cal is None:
            return Outcome(False, "일정표를 만들려면 캘린더가 연결돼 있어야 해요 (`연결.bat`). 방송 일정을 캘린더에 넣어 두시면 그걸로 그려요.")
        start = dt_.now().replace(hour=0, minute=0, second=0, microsecond=0)
        try:
            evs = cal.call(op="events", start=start, end=start + td_(days=7))["items"]
        except Exception as e:
            return Outcome(False, f"일정을 못 읽었어요: {e}")
        evs = schedimg.stream_events(evs)
        if not evs:
            return Outcome(False, "다음 7일 일정에 방송 관련 일정(방송·뱅온·휴방·합방·저챗 같은 말이 든 일정)이 없어요.")
        font = schedimg.korean_font(getattr(self.app.cfg.parts, "schedule_font", ""))
        table = schedimg.rows(evs, start)
        out = _Path(self.data_dir or ".") / "schedule" / f"방송 일정표 {start:%Y-%m-%d}.png"
        from jarvis.mind.convert import _free

        out = schedimg.draw(table, f"이번 주 방송 일정  {start:%m/%d} ~ {(start + td_(days=6)):%m/%d}", _free(out), font)
        msg = f"방송 일정표를 만들었어요: {out} (방송 일정 {len(evs)}개). 어디에도 올리지 않았어요."
        if font is None:
            msg += " 한글 글꼴을 못 찾아서 글자가 깨질 수 있어요 (설정 [parts] schedule_font 에 글꼴 파일을 넣어 주세요)."
        return Outcome(True, msg)

    def _do_random(self, a, u, text) -> Outcome:
        from jarvis.mind import rand

        op = a.get("op")
        if op == "dice":
            ds = rand.dice(int(a.get("n") or 1))
            return Outcome(True, f"🎲 {', '.join(map(str, ds))}" + (f" (합 {sum(ds)})" if len(ds) > 1 else ""))
        if op == "coin":
            return Outcome(True, f"🪙 {rand.coin()}")
        if op == "lotto":   # '로또 번호 뽑아줘': 1~45 중 서로 다른 6개 (로또 6/45), 재미로만. 사지는 않음
            import random as random_

            ns = sorted(random_.SystemRandom().sample(range(1, 46), 6))
            return Outcome(True, "로또 번호 (1~45 중 6개, 재미로 뽑은 거예요. 사지는 않아요): " + ", ".join(map(str, ns)))
        if op == "number":
            lo, hi = int(a.get("lo", 1)), int(a.get("hi", 100))
            return Outcome(True, f"{min(lo, hi)}~{max(lo, hi)} 중에서: {rand.number(lo, hi)}")
        items = rand.split_items(str(a.get("items") or ""))
        if len(items) < 2:
            return Outcome(False, "고를 것을 두 개 이상 말해 주세요. 예: 짜장, 짬뽕, 볶음밥 중에 골라줘")
        return Outcome(True, f"{len(items)}개 중에서: {rand.pick(items)}")

    # --- 복사 기록 · 자주 쓰는 문구 · 글자 수 · 나라별 시간 ------------------------------
    def _do_cliphist(self, a, u, text) -> Outcome:
        from datetime import datetime as dt_

        from jarvis.core.clipboard import write_text
        from jarvis.mind.cliphist import ClipHistory

        h = getattr(self.app, "cliphist", None)
        op = a.get("op")
        if op == "on":
            if h is None:
                h = self.app.cliphist = ClipHistory()
            h.start()
            return Outcome(True, "복사 기록을 켰어요. 앞으로 복사하는 글을 PC 램에만 20개까지 기억해요 (파일에 안 남기고, 비밀번호 관리자에서 복사한 것·비밀번호처럼 보이는 글은 빼요).")
        if h is None or not h.on:
            if op in ("off", "clear"):
                return Outcome(True, "복사 기록은 꺼져 있어요.")
            return Outcome(False, "복사 기록이 꺼져 있어요. '복사 기록 켜줘'라고 하시면 그때부터 기억해요.")
        if op == "off":
            h.stop()
            return Outcome(True, "복사 기록을 끄고 기억하던 것도 지웠어요.")
        if op == "clear":
            h.items.clear()
            return Outcome(True, "복사 기록을 비웠어요.")
        items = h.newest_first()
        if not items:
            return Outcome(True, "켠 뒤로 복사한 글이 아직 없어요." + (f" (비밀번호처럼 보여서 뺀 것 {h.skipped}개)" if h.skipped else ""))
        if op == "copy":
            n = int(a.get("n") or 0)
            if not 1 <= n <= len(items):
                return Outcome(False, f"{n}번이 없어요. 1~{len(items)}번 중에서 말해 주세요.")
            if not (self.clipboard_writer or write_text)(items[n - 1][1]):
                return Outcome(False, "클립보드에 넣지 못했어요.")
            return Outcome(True, f"{n}번을 다시 복사해 뒀어요. Ctrl+V 로 붙여 넣으시면 돼요.")
        lines = []
        for i, (t0, body) in enumerate(items[:10], 1):
            one = " ".join(body.split())
            lines.append(f"{i}. {dt_.fromtimestamp(t0):%H:%M} {one[:60]}{'…' if len(one) > 60 else ''}")
        return Outcome(True, "최근 복사한 글 (새것부터, 이 답은 대화 기록에 남기지 않아요):\n" + "\n".join(lines)
                       + "\n'복사 기록 2번 다시 복사해줘'처럼 말하면 다시 복사해요.", {"private": True})

    def _do_snippet(self, a, u, text) -> Outcome:
        import time as t_

        from jarvis.core.clipboard import write_text
        from jarvis.mind import snippets as sn

        d = _Path(self.data_dir or ".")
        op, name = a.get("op"), str(a.get("name") or "").strip()
        if op == "save":
            body = str(a.get("body") or "").strip()
            if not name or not body:
                return Outcome(False, "예: 상용구 저장해줘: 방송 인사말 = 안녕하세요 천마입니다")
            return Outcome(True, sn.save(d, name, body))
        if op == "list":
            items = sn.load(d)["items"]
            if not items:
                return Outcome(True, "저장한 문구가 없어요. 예: 상용구 저장해줘: 방송 인사말 = 안녕하세요")
            return Outcome(True, "저장한 문구:\n" + "\n".join(f"- {k}: {v[:40]}{'…' if len(v) > 40 else ''}" for k, v in items.items()))
        if op == "remove":
            return Outcome(True, sn.remove(d, name))
        hit = sn.find(d, name)
        if hit is None:
            names = list(sn.load(d)["items"])
            return Outcome(False, f"'{name}' 문구가 없어요." + (f" 저장한 것: {', '.join(names[:10])}." if names else "")
                           + f" 저장하려면 '상용구 저장해줘: {name} = 내용'처럼 말씀해 주세요.")
        key, body = hit
        if not (self.clipboard_writer or write_text)(body):
            return Outcome(False, "클립보드에 넣지 못했어요.")
        if op == "copy":
            return Outcome(True, f"'{key}' 문구를 복사해 뒀어요. Ctrl+V 로 붙여 넣으시면 돼요.")
        ctl = self._part(Kind.ACT)
        if ctl is None:
            return Outcome(True, f"'{key}' 문구를 복사해 뒀어요. 키보드를 쓸 수 없어서 Ctrl+V 는 직접 눌러 주세요.")
        if not self.gate.allow("paste_text", f"지금 커서가 있는 칸에 '{key}' 문구를 붙여 넣을게요 (보내기는 안 눌러요)"):
            return Outcome(False, f"알겠어요. '{key}' 문구는 복사만 해 뒀어요.")
        t_.sleep(0.2)
        ctl.call(op="hotkey", key="ctrl+v")
        return Outcome(True, f"'{key}' 문구를 붙여 넣었어요. 보내기(Enter)는 직접 눌러 주세요.")

    def _do_charcount(self, a, u, text) -> Outcome:
        from jarvis.core.clipboard import read_text

        body = str(a.get("text") or "")
        src = "말씀하신 글"
        if not body:
            body = (self.clipboard_reader or read_text)()
            src = "복사한 글"
        if not body.strip():
            return Outcome(False, "셀 글이 없어요. 글을 복사(Ctrl+C)한 뒤 '복사한 글 글자 수 세줘'라고 해 주세요.")
        n_all = len(body.strip("\r\n"))
        n_nospace = len("".join(body.split()))
        n_lines = len(body.strip("\r\n").splitlines()) or 1
        n_bytes = len(body.encode("utf-8"))
        return Outcome(True, f"{src}: 공백 포함 {n_all:,}자, 공백 빼고 {n_nospace:,}자, {n_lines:,}줄 (UTF-8 {n_bytes:,}바이트)")

    def _do_worldtime(self, a, u, text) -> Outcome:
        from jarvis.mind.worldtime import answer

        try:
            return Outcome(True, answer(str(a.get("text") or text)))
        except Exception as e:
            return Outcome(False, f"시간을 계산하지 못했어요: {e} (윈도우는 tzdata 부품이 필요해요. install.ps1 을 다시 실행해 주세요)")

    # --- 치지직 채팅 보내기·공지·설정 ----------------------------------------------------
    chat_ops_factory = None   # 시험용

    def _do_chzzk_chat(self, a, u, text) -> Outcome:
        """'채팅창에 "잠깐 쉴게요" 보내줘', '채팅 공지 올려줘: ...', '슬로우 모드 10초로 해줘', '채팅 설정 보여줘'.
        시청자에게 바로 보이는 일이라 늘 먼저 묻는다 (말씀하신 글 그대로, 덧붙이지 않음)."""
        from jarvis.connect.secrets import SecretStore
        from jarvis.remote.chzzk import ChatOps, ChzzkAuth, settings_text

        ops = (self.chat_ops_factory or (lambda: ChatOps(ChzzkAuth(SecretStore(self.data_dir)))))()
        op = a.get("op")
        need = {"send": "채팅 메시지 쓰기", "blind": "채팅 메시지 쓰기", "notice": "채팅 공지 쓰기", "settings": "채팅 설정 조회", "set": "채팅 설정 조회·변경"}.get(op, "")
        try:
            if op in ("send", "notice"):
                msg = str(a.get("message") or "").strip()
                if not msg:
                    return Outcome(False, "보낼 글을 말해 주세요. 예: 채팅창에 \"잠깐 쉴게요\" 보내줘")
                if len(msg) > ChatOps.MAX:
                    return Outcome(False, f"치지직 채팅은 {ChatOps.MAX}자까지예요 (지금 {len(msg)}자). 줄여서 다시 말해 주세요.")
                what = "채팅창에 보낼까요" if op == "send" else "채팅 공지로 올릴까요"
                if not self.gate.allow("chzzk_post", f"치지직 {what}? (시청자 모두에게 보여요)\n{msg}"):
                    return Outcome(False, "알겠어요, 올리지 않았어요.")
                if op == "send":
                    ops.send(msg)
                    return Outcome(True, f"치지직 채팅창에 보냈어요: {msg}")
                ops.notice(msg)
                return Outcome(True, f"치지직 채팅 공지로 올렸어요: {msg}")
            if op == "blind":
                where, shown = self.last_chat_shown
                chat = getattr(self.app, "chzzk", None)
                pool = list(getattr(chat, "recent", []) or [])
                n, nick = int(a.get("n") or 0), str(a.get("nick") or "").strip()
                if n:
                    if where != "치지직" or not 1 <= n <= len(shown):
                        return Outcome(False, "몇 번 채팅인지 모르겠어요. 먼저 '방송 채팅 보여줘'로 번호를 보고 말해 주세요.")
                    m = shown[n - 1]
                elif nick:
                    mine = [x for x in pool if x.get("nick") == nick]
                    if not mine:
                        return Outcome(False, f"최근 치지직 채팅에서 '{nick}' 의 글을 못 찾았어요.")
                    m = mine[-1]
                else:
                    return Outcome(False, "어떤 채팅을 가릴지 말해 주세요. 예: 채팅 3번 가려줘, ○○ 채팅 가려줘")
                if not self.gate.allow("chzzk_blind", f"치지직 채팅을 가릴까요? (시청자 모두에게서 가려져요)\n{m.get('nick')}: {m.get('text', '')[:80]}"):
                    return Outcome(False, "알겠어요, 가리지 않았어요.")
                ops.blind(m.get("chan", ""), m.get("ms") or 0, m.get("sender", ""))
                return Outcome(True, f"{m.get('nick')} 님의 채팅을 가렸어요.", {"private": True})
            cur = ops.settings()
            if op == "settings":
                return Outcome(True, "지금 치지직 채팅 설정: " + settings_text(cur))
            changes = {k: v for k, v in a.items() if k in ChatOps.KEYS}
            after = {**cur, **changes}
            if all(cur.get(k) == v for k, v in changes.items()):
                return Outcome(True, "이미 그렇게 돼 있어요: " + settings_text(cur))
            if not self.gate.allow("chzzk_chat_settings", f"치지직 채팅 설정을 바꿀까요?\n지금: {settings_text(cur)}\n바꾸면: {settings_text(after)}"):
                return Outcome(False, "알겠어요, 바꾸지 않았어요.")
            ops.update(**changes)
            return Outcome(True, "치지직 채팅 설정을 바꿨어요: " + settings_text(after))
        except ValueError as e:
            return Outcome(False, str(e))
        except Exception as e:
            return Outcome(False, f"치지직 채팅을 다루지 못했어요: {e} (`연결.bat` 치지직에서 '{need}' 권한이 필요해요)")

    channel_info_factory = None   # 시험용

    def _do_chzzk_channel(self, a, u, text) -> Outcome:
        """'내 채널 팔로워 몇 명이야', '최근 팔로워 누구야', '구독자 몇 명이야'. 팔로워 수는 날짜별 숫자만 남겨 늘어난 걸 알려 줌."""
        from jarvis.connect.secrets import SecretStore
        from jarvis.remote.chzzk import ChannelInfo, ChzzkAuth

        ci = (self.channel_info_factory or (lambda: ChannelInfo(ChzzkAuth(SecretStore(self.data_dir)))))()
        op = a.get("op") or "count"
        need = {"count": "유저 정보 조회", "followers": "채널 팔로워 조회", "subscribers": "채널 구독자 조회"}[op]
        try:
            if op == "followers":
                rows, more = ci.followers()
                rows.sort(key=lambda x: str(x.get("createdDate", "")), reverse=True)
                if not rows:
                    return Outcome(True, "팔로워가 아직 없어요.")
                lines = [f"{i}. {x.get('channelName', '')} ({str(x.get('createdDate', ''))[:16].replace('T', ' ')})" for i, x in enumerate(rows[:10], 1)]
                tail = f"\n(팔로워가 많아서 {len(rows)}명까지만 보고 고른 거라, 더 최근 팔로워가 빠졌을 수 있어요)" if more else ""
                return Outcome(True, "최근 팔로워 (시청자 정보라 대화 기록에 안 남겨요):\n" + "\n".join(lines) + tail, {"private": True})
            if op == "subscribers":
                rows, more = ci.subscribers()
                if not rows:
                    return Outcome(True, "구독자가 아직 없어요.")
                t2 = sum(1 for x in rows if int(x.get("tierNo") or 1) == 2)
                head = f"구독자 {len(rows)}명{' 넘게' if more else ''}" + (f" (2티어 {t2}명)" if t2 else "")
                recent = ", ".join(f"{x.get('channelName', '')}({x.get('month', '?')}개월)" for x in rows[:5])
                return Outcome(True, f"{head}. 최근 구독: {recent}", {"private": True})
            me = ci.me()
            ch = ci.channel(me.get("channelId", ""))
            n = ch.get("followerCount")
            if n is None:
                return Outcome(False, "팔로워 수를 못 읽었어요 (채널 정보가 비어 있어요).")
            from jarvis.mind import followers as fl

            d = _Path(self.data_dir or ".")
            first = not fl.history(d)
            fl.record(d, int(n))
            msg = f"{ch.get('channelName') or me.get('channelName', '')} 채널 팔로워 {int(n):,}명이에요."
            c1, c7 = fl.change(d, 1), fl.change(d, 7)
            if c1 is not None:
                msg += f" 어제보다 {c1[1]:+,}명."
            if c7 is not None:
                msg += f" 일주일 전보다 {c7[1]:+,}명."
            if first:
                msg += " 오늘부터 숫자를 남겨 두고, 다음에 물어보시면 얼마나 늘었는지 알려 드릴게요."
            return Outcome(True, msg)
        except Exception as e:
            return Outcome(False, f"치지직 채널 정보를 못 읽었어요: {e} (`연결.bat` 치지직에서 '{need}' 권한이 필요해요)")

    youtube_stats_factory = None   # 시험용

    fg_reader = None   # 시험용 (앞 창 읽기)

    _CLOSE_KEYS = {"alt+f4", "ctrl+w", "ctrl+f4", "ctrl+shift+w", "ctrl+q"}

    def _key_check(self, key: str, where: str = "") -> Outcome | None:
        """누르기 전에: 파일을 아주 지우는 키는 안 누름, 창·탭·프로그램 닫는 키와 화면 잠금은 먼저 물음.
        탐색기·바탕 화면에서 Delete 는 파일을 지우니 안 누름. 막으면 Outcome, 눌러도 되면 None."""
        k = re.sub(r"\s+", "", str(key).lower()).replace("del+", "delete+")
        k = re.sub(r"\bdel$", "delete", k)
        parts = set(k.split("+"))
        if {"ctrl", "alt"} <= parts and ("delete" in parts or "del" in parts):
            return Outcome(False, "Ctrl+Alt+Delete 는 윈도우가 프로그램이 대신 누르지 못하게 막아 둔 키라 누를 수 없어요. 직접 눌러 주세요.")
        if "delete" in parts and "shift" in parts:
            return Outcome(False, "Shift+Delete 는 파일을 휴지통 없이 아주 지울 수 있는 키라 누르지 않아요.")
        if "delete" in parts:
            read = self.fg_reader
            if read is None:
                from jarvis.core.foreground import foreground as read
            fg = read() or {}
            if (fg.get("process") or "").lower() == "explorer.exe":
                return Outcome(False, "지금 앞에 파일 탐색기(또는 바탕 화면)가 있어서 Delete 를 누르면 파일이 지워져요. 파일은 지우지 않아요.")
            if not self.gate.allow("press_delete", f"앞 창{where}에서 Delete 키를 누를까요? (고른 것이 지워져요)"):
                return Outcome(False, "알겠어요, 누르지 않았어요.")
            return None
        if k in self._CLOSE_KEYS and not self.gate.allow("close_app", f"앞 창{where}을(를) 닫는 {key} 를 누를까요?"):
            return Outcome(False, "알겠어요, 닫지 않았어요.")
        if k == "win+l" and not self.gate.allow("lock_screen", "Win+L 로 화면을 잠글까요?"):
            return Outcome(False, "알겠어요, 잠그지 않았어요.")
        return None

    def _shortcut(self, part, a) -> Outcome:
        """'저장해줘' -> 앞 창에 Ctrl+S. '크롬에서 새 탭 열어줘' -> 크롬 창을 앞으로 가져온 뒤.
        자비스 채팅 창이 앞에 있으면 누르지 않음 (거기 누르면 소용없어서). 탭 닫기는 먼저 묻기."""
        key, label, app = a["key"], a["label"], a.get("app", "")
        if app:
            got = self._do_window_focus({"name": app}, {}, "")
            if not got.ok:
                return got
        read = self.fg_reader
        if read is None:
            from jarvis.core.foreground import foreground as read
        fg = read() or {}
        title = str(fg.get("title", ""))
        if title.startswith("자비스") and not app and not key.startswith("win+"):   # 채팅 창에 누르면 소용없음 (윈도우 키 조합은 창과 상관없음)
            return Outcome(False, f"지금 앞에 자비스 채팅 창이 있어서 {label}을(를) 누르지 않았어요. 목소리로 말씀하시거나 "
                                  f"'크롬에서 {label}해줘'처럼 창을 같이 말해 주세요.")
        if key == "ctrl+w" and not self.gate.allow("close_tab", f"'{title[:40]}' 창의 탭을 닫을까요? (Ctrl+W)"):
            return Outcome(False, "알겠어요, 탭을 닫지 않았어요.")
        if key != "ctrl+w":
            stop = self._key_check(key, f" '{title[:40]}'" if title else "")
            if stop is not None:
                return stop
        ok = part.call(op="hotkey" if "+" in key else "key", key=key)
        where = f" ('{title[:40]}' 창)" if title else ""
        shown = "+".join({"ctrl": "Ctrl", "alt": "Alt", "shift": "Shift", "win": "Win", "oem_plus": "'+'", "oem_minus": "'-'"}.get(k, k.upper())
                         for k in key.split("+"))
        if key.startswith("win+"):
            where = ""
        return Outcome(ok, f"{shown}({label})를 눌렀어요{where}." if ok else "멈춘 상태라 누르지 않았어요.")

    def _do_window_snap(self, a, u, text) -> Outcome:
        """'이 창 최대화해줘', '크롬 창 왼쪽 반으로'. 열려 있는 창만, 창을 닫지 않음."""
        from jarvis.core import winlayout

        be = self.win_backend or winlayout.backend()
        if be is None:
            return Outcome(False, "창 다루기(옮기기·닫기)는 윈도우에서만 할 수 있어요.")
        if a.get("pair"):   # '크롬이랑 메모장 반반'
            o1 = self._do_window_snap({"how": "left", "name": a.get("name")}, u, text)
            if not o1.ok:
                return o1
            o2 = self._do_window_snap({"how": "right", "name": a["pair"]}, u, text)
            return Outcome(o2.ok, o1.text + "\n" + o2.text)
        how = str(a.get("how") or "")
        word = {"max": "최대화", "min": "최소화", "restore": "원래 크기로", "left": "왼쪽 반으로", "right": "오른쪽 반으로",
                "top": "위쪽 반으로", "bottom": "아래쪽 반으로", "close": "닫기"}.get(how)
        if word is None:
            return Outcome(False, "창을 어떻게 할지 모르겠어요 (최대화·최소화·원래대로·왼쪽 반·오른쪽 반).")
        name = str(a.get("name") or "").strip()
        if name:
            wins = winlayout.find_windows(be, name)
            if not wins:
                return Outcome(False, f"열려 있는 '{name}' 창을 못 찾았어요.")
            if len(wins) > 1 and len({w[1] for w in wins}) > 1:
                return Outcome(False, "여러 창이 맞아요. 제목으로 골라 주세요: " + ", ".join(f"'{w[2][:30]}'" for w in wins[:5]))
            hwnd, _, title = wins[0]
        else:
            read = self.fg_reader
            if read is None:
                from jarvis.core.foreground import foreground as read
            fg = read() or {}
            title, hwnd = str(fg.get("title", "")), fg.get("hwnd")
            if not hwnd:
                return Outcome(False, "앞에 있는 창을 못 찾았어요. '크롬 창 최대화해줘'처럼 창 이름을 같이 말해 주세요.")
            if title.startswith("자비스"):
                return Outcome(False, "지금 앞에 자비스 채팅 창이 있어요. '크롬 창 최대화해줘'처럼 창 이름을 같이 말해 주세요.")
        if how == "close":   # 창의 X 단추와 같은 WM_CLOSE: 저장 안 한 게 있으면 그 프로그램이 물음. 늘 먼저 묻기
            if not self.gate.allow("window_close", f"'{title[:40]}' 창을 닫을까요? (저장 안 한 내용이 있으면 그 프로그램이 물어봐요)"):
                return Outcome(False, "알겠어요, 창을 닫지 않았어요.")
            if not be.close(int(hwnd)):
                return Outcome(False, f"'{title[:40]}' 창에 닫기를 보내지 못했어요.")
            return Outcome(True, f"'{title[:40]}' 창에 닫기를 보냈어요 (창의 X 단추와 같아요).")
        if not self.gate.allow("window_place", f"'{title[:40]}' 창 {word}"):
            return Outcome(False, "알겠어요, 창을 그대로 뒀어요.")
        if not be.snap(int(hwnd), how):
            return Outcome(False, f"'{title[:40]}' 창을 {word} 못 했어요.")
        return Outcome(True, f"'{title[:40]}' 창을 {word} 했어요.")

    def _do_window_focus(self, a, u, text) -> Outcome:
        """'크롬 창 앞으로 가져와줘', '메모장으로 전환해줘'. 열려 있는 창만 (새로 켜지 않음)."""
        from jarvis.core import winlayout

        be = self.win_backend or winlayout.backend()
        if be is None:
            return Outcome(False, "창 바꾸기는 윈도우에서만 할 수 있어요.")
        name = str(a.get("name") or "").strip()
        wins = winlayout.find_windows(be, name)
        if not wins:
            return Outcome(False, f"열려 있는 '{name}' 창을 못 찾았어요. 켜려면 '{name} 열어줘'라고 해 주세요.")
        if len(wins) > 1 and len({w[1] for w in wins}) > 1:
            return Outcome(False, "여러 창이 맞아요. 제목으로 골라 주세요: " + ", ".join(f"'{w[2][:30]}'" for w in wins[:5]))
        hwnd, exe, title = wins[0]
        if not self.gate.allow("window_focus_change", f"'{title[:40]}' 창을 앞으로 가져오기"):
            return Outcome(False, "알겠어요, 창을 바꾸지 않았어요.")
        if not be.focus(hwnd):
            return Outcome(False, f"'{title[:40]}' 창을 앞으로 못 가져왔어요. 윈도우가 다른 프로그램이 창을 바꾸는 걸 막았을 수 있어요 (작업 표시줄에서 깜빡일 수 있음).")
        return Outcome(True, f"'{title[:40]}' 창을 앞으로 가져왔어요." + (f" (같은 프로그램 창이 {len(wins)}개라 첫 번째)" if len(wins) > 1 else ""))

    last_fact_list: list = []   # '나에 대해 뭐 기억해?'로 보여 준 (id, 글)
    last_hidden_list: list = []   # '잊은 기억 보여줘'로 보여 준 (id, 글)

    def _do_memory_view(self, a, u, text) -> Outcome:
        """기억한 것을 번호와 함께 보여 줌 ('3번 기억 ~로 고쳐줘'로 고침)."""
        from datetime import datetime as dt_

        if a.get("hidden"):
            rows = self.memory.hidden_facts(30)
            if not rows:
                return Outcome(True, "잊은(숨긴) 기억이 없어요.")
            self.last_hidden_list = [(i, txt) for i, _t, txt in rows]
            return Outcome(True, f"잊은 기억 {len(rows)}개 (지우지 않고 숨겨 둔 것, 되살리려면 '2번 기억 다시 살려줘'):\n" + "\n".join(
                f"{k}. {txt[:100]} ({dt_.fromtimestamp(t):%m-%d} 숨김)" for k, (_i, t, txt) in enumerate(rows, 1)))
        if a.get("fixed"):
            rows = self.memory.fixed_facts(10)
            if not rows:
                return Outcome(True, "고친 기억이 없어요.")
            return Outcome(True, "고친 기억 (예전 것은 지우지 않고 남겨 둠):\n" + "\n".join(
                f"- {dt_.fromtimestamp(t):%m-%d %H:%M} '{old[:60]}' → '{new[:60]}'" for old, new, t in rows))
        q = str(a.get("query") or "").strip()
        rows = self.memory.fact_rows(q or None, 30)
        need = str(a.get("require") or "").strip()
        if need:   # '엄마 주소 뭐야': 그 사람 이름이 든 기억만 (다른 사람 주소를 답하지 않게)
            rows = [r for r in rows if need in r[2]]
            if not rows:   # '김팀장 메일 주소 뭐야' 인데 기억은 '김팀장 메일은 kim@…' ('주소'라는 말이 없음)
                cand = self.memory.fact_rows(need, 30)
                rows = [r for r in cand if "@" in r[2]] if "메일" in q else [r for r in cand if re.search(r"(주소|시|구|동|로|길)\s*\d|주소", r[2])]
            if not rows:
                return Outcome(False, f"'{need}' 주소는 기억하는 게 없어요. '{need} 메일 주소는 abc@naver.com 이야 기억해'처럼 알려 주시면 기억해 둘게요.")
        if q and not rows:   # 글자가 그대로 안 들어 있으면 비슷한 기억으로 ('좋아하는 음식' → '떡볶이를 좋아해')
            near = set(self.memory.facts(q, k=5))
            rows = [r for r in self.memory.fact_rows(None, 1000) if r[2] in near]
        if not rows:
            return Outcome(True, f"'{q}' 에 대해 기억하는 게 없어요." if q else "아직 기억한 게 없어요. '~ 기억해줘'라고 말씀해 주시면 기억해요.")
        self.last_fact_list = [(i, txt) for i, _t, txt in rows]
        lines = [f"{'‘' + q + '’ 관련 ' if q else ''}기억하는 것 {len(rows)}개 (최근 것부터, 고치려면 '3번 기억 ~로 고쳐줘'):"]
        lines += [f"{n}. {txt[:100]} ({dt_.fromtimestamp(t):%m-%d})" for n, (_i, t, txt) in enumerate(rows, 1)]
        return Outcome(True, "\n".join(lines))

    def _do_memory_fix(self, a, u, text) -> Outcome:
        new = str(a.get("text") or "").strip()
        if not new:
            return Outcome(False, "무엇으로 고칠지 말씀해 주세요.")
        if a.get("number"):
            n = int(a["number"])
            if not (1 <= n <= len(self.last_fact_list)):
                return Outcome(False, "몇 번 기억인지 모르겠어요. 먼저 '나에 대해 뭐 기억해?'라고 해 주세요.")
            fid, old = self.last_fact_list[n - 1]
        else:
            q = str(a.get("query") or "").strip()
            rows = self.memory.fact_rows(q, 10) if q else []
            if not rows:
                return Outcome(False, f"'{q}' 이(가) 들어간 기억을 못 찾았어요. '나에 대해 뭐 기억해?'로 번호를 보고 고쳐 주세요.")
            if len(rows) > 1:
                self.last_fact_list = [(i, txt) for i, _t, txt in rows]
                return Outcome(False, f"'{q}' 기억이 {len(rows)}개예요. 번호로 골라 주세요 ('2번 기억 ~로 고쳐줘'):\n"
                               + "\n".join(f"{k}. {txt[:100]}" for k, (_i, _t, txt) in enumerate(rows, 1)))
            fid, old = rows[0][0], rows[0][2]
            new = re.sub(r"^.{1,30}?\s*(이|가)?\s*아니(고|라|구)\s*,?\s+(?=\S)", "", new)   # '3월 5일 아니고 4월 5일' -> '4월 5일'
            new = f"[정결 님이 고쳐 줌] {q}: {new}" if q not in new else f"[정결 님이 고쳐 줌] {new}"
        if not self.memory.fix_fact(fid, new):
            return Outcome(False, "그 기억은 이미 고쳐졌거나 없어요. '나에 대해 뭐 기억해?'로 다시 봐 주세요.")
        self.memory.add("fact", new, meta={"fact": new, "fixed_from": old}, importance=1.0)
        self.last_fact_list = []
        return Outcome(True, f"고쳤어요: '{old[:60]}' → '{new[:80]}' (예전 기억은 지우지 않고 '고쳐짐'으로 남겨 뒀어요)")

    def _do_agent_resume(self, a, u, text) -> Outcome:
        """'아까 멈춘 거 이어서 해줘': '그만'·마우스·'아니오'로 멈춘 화면 조작을 지금 화면에서 이어서 함."""
        st = self.agent.last_stopped
        if st is None or time.time() - st[2] > 6 * 3600:
            return Outcome(False, "멈춘 화면 조작이 없어요.")
        goal, done, _ = st
        if self._part(Kind.LANGUAGE) is None:
            return Outcome(False, "여러 걸음 화면 조작은 언어 부품(Ollama)이 켜져 있어야 해요.")
        if not self.gate.allow("computer_task", f"멈췄던 화면 조작 이어서 하기: {goal}"):
            return Outcome(False, "알겠어요, 이어서 하지 않았어요.")
        self.gate.stopped = False   # 마우스로 멈춘 것도 말로 이어서 하라고 하셨으니 풂
        r = self.agent.run(goal, done_before=done)
        body = "\n".join(r.steps) or "(한 일 없음)"
        return Outcome(r.ok, f"'{goal}' 이어서 했어요: {r.reason}\n{body}" if r.ok else f"'{goal}' 이어서 하다가 멈췄어요: {r.reason}\n{body}")

    def _do_agent_redo(self, a, u, text) -> Outcome:
        """'아까 한 거 다시 해줘': 마지막으로 끝까지 해낸 화면 조작의 목표와 걸음을 보여 주고, 다시 할지 묻는다.
        걸음을 그대로 따라 누르지 않고, 지금 화면을 보면서 같은 목표를 다시 한다 (화면이 바뀌었을 수 있어서)."""
        rec = self.memory.recent(1, kind="recipe")
        if not rec:
            return Outcome(False, "끝까지 해낸 화면 조작 기록이 아직 없어요.")
        goal = rec[0].context
        steps = list((rec[0].meta or {}).get("steps", []))
        shown = "\n".join(steps[:12]) or "(걸음 기록 없음)"
        if not self.gate.allow("computer_task_redo", f"아까 한 화면 조작 '{goal}' 을(를) 다시 할까요? 지난번 걸음:\n{shown}"):
            return Outcome(False, "알겠어요, 다시 하지 않았어요.")
        if self._part(Kind.LANGUAGE) is None:
            return Outcome(False, "여러 걸음 화면 조작은 언어 부품(Ollama)이 켜져 있어야 해요.")
        r = self.agent.run(goal)
        body = "\n".join(r.steps) or "(한 일 없음)"
        return Outcome(r.ok, f"'{goal}' 다시 했어요: {r.reason}\n{body}" if r.ok else f"'{goal}' 을(를) 다시 못 끝냈어요: {r.reason}\n{body}")

    def _do_recall(self, a, u, text) -> Outcome:
        """'어제 내가 뭐라고 했지?': 기억에 남은 말 그대로 보여 줌 (요약·지어내기 없음)."""
        from jarvis.mind.recall import find

        return Outcome(True, find(self.memory, a.get("text") or text))

    def _do_selflm_status(self, a, u, text) -> Outcome:
        """'자체 모델 얼마나 컸어?': 크기, 배운 양, 일 종류별 Qwen3 와 같은 비율, 넘겨받은 일, 고쳐 주신 대화 수."""
        rep = self.app.selflm_report() if hasattr(self.app, "selflm_report") else "자체 모델 상태를 못 읽었어요."
        n_fix = 0
        if self.data_dir is not None:
            from jarvis.mind.corpus import read

            n_fix = sum(1 for _ in read(self.data_dir, "fix"))
        if n_fix:
            rep += f"\n고쳐 주신 대화 {n_fix}개를 다음 학습 때 더 무겁게 배워요."
        return Outcome(True, rep)

    zabbix_factory = None   # 시험용

    def _zabbix_client(self):
        from jarvis.connect.secrets import SecretStore
        from jarvis.remote.zabbix import Zabbix

        c = self.app.cfg.connect
        tok = SecretStore(self.data_dir).get("zabbix:token")
        if not c.zabbix_url or not tok:
            return None
        return (self.zabbix_factory or Zabbix)(c.zabbix_url, tok)

    def _do_zabbix(self, a, u, text) -> Outcome:
        """'자빅스 문제 보여줘', '자빅스 심각한 문제 생기면 알려줘'. 자빅스에서 아무것도 바꾸지 않음 (확인 처리도 안 함)."""
        from jarvis.remote import zabbix as zb

        c = self.app.cfg.connect
        op = a.get("op") or "show"
        lw = getattr(self.app, "livewatch", None)
        w = getattr(lw, "zabbix", None)
        if op == "watch_off":
            zb.save_on(self.data_dir, False)
            if w is not None:
                w.stop()
            return Outcome(True, "자빅스 알림을 껐어요.")
        cl = self._zabbix_client()
        if cl is None:
            return Outcome(False, "자빅스 주소나 API 토큰이 없어요. 설정 `[connect] zabbix_url` 에 주소를 넣고 `연결.bat` 13번에서 토큰을 넣어 주세요.")
        if op == "watch_on":
            zb.save_on(self.data_dir, True)
            sev = zb.SEVERITY[max(0, min(5, int(c.zabbix_alert_min)))]
            if w is not None:
                w.min_severity = int(c.zabbix_alert_min)
                w.start()
            return Outcome(True, f"자빅스에 {sev} 이상 문제가 새로 생기면 1~2분 안에 알려 드릴게요 (지금 열려 있는 건 빼고). 끄려면 \"자빅스 알림 그만\".")
        try:
            ps = cl.problems(int(a.get("min") or 0), limit=50)
        except (OSError, RuntimeError, ValueError) as e:
            return Outcome(False, f"자빅스에 붙지 못했어요 ({c.zabbix_url}): {e}")
        return Outcome(True, zb.problems_text(ps))

    def _do_youtube_stats(self, a, u, text) -> Outcome:
        """'유튜브 구독자 몇 명이야', '최근 영상 조회수 알려줘' (공개 숫자, API 키)."""
        from jarvis.connect.secrets import SecretStore
        from jarvis.mind import followers as fl
        from jarvis.remote.youtube import YouTubeStats

        try:
            if self.youtube_stats_factory is not None:
                ys = self.youtube_stats_factory()
            else:
                key = SecretStore(self.data_dir).get("youtube:key")
                if not key:
                    return Outcome(False, "유튜브 API 키가 없어요. `연결.bat` 11번에서 넣어 주세요.")
                ys = YouTubeStats(key, self.app.cfg.connect.youtube_channel_id)
            if a.get("op") == "videos":
                vs = ys.recent_videos(5)
                if not vs:
                    return Outcome(True, "올린 공개 영상이 없어요.")
                lines = []
                for i, v in enumerate(vs, 1):
                    extra = "".join([f", 좋아요 {v['likes']:,}" if v["likes"] is not None else "",
                                     f", 댓글 {v['comments']:,}" if v["comments"] is not None else ""])
                    live = " (라이브 중)" if v["live"] == "live" else " (예정)" if v["live"] == "upcoming" else ""
                    lines.append(f"{i}. {v['title'][:40]}{live} - {v['published'][:10]}, 조회 {v['views']:,}{extra}")
                return Outcome(True, "최근 유튜브 영상:\n" + "\n".join(lines))
            ch = ys.channel()
            if ch["subs"] is None:
                return Outcome(True, f"{ch['title']} 채널은 구독자 수를 숨겨 두어서 API 키로는 못 봐요. 영상 {ch['videos']:,}개, 전체 조회 {ch['views']:,}회.")
            d = _Path(self.data_dir or ".")
            fl.record(d, ch["subs"], kind="youtube")
            msg = f"{ch['title']} 유튜브 구독자 {ch['subs']:,}명이에요 (유튜브가 세 자리까지만 알려 줘서 대략이에요). 공개 영상 {ch['videos']:,}개, 전체 조회 {ch['views']:,}회."
            c1, c7 = fl.change(d, 1, kind="youtube"), fl.change(d, 7, kind="youtube")
            if c1 is not None:
                msg += f" 어제보다 {c1[1]:+,}명."
            if c7 is not None:
                msg += f" 일주일 전보다 {c7[1]:+,}명."
            return Outcome(True, msg)
        except Exception as e:
            return Outcome(False, f"유튜브 채널 숫자를 못 읽었어요: {e}")

    discord_sender = None   # 시험용

    def _do_discord_post(self, a, u, text) -> Outcome:
        """'디스코드에 방송 시작 알림 보내줘', '디스코드 공지에 "..." 올려줘'. 봇으로 정해 둔 채널에 올림.
        남에게 보이는 글이라 늘 먼저 물어보고, @everyone 같은 부르기는 울리지 않게 보냄."""
        from jarvis.connect.secrets import SecretStore
        from jarvis.remote.discord_bot import send_message

        c = self.app.cfg.connect
        store = SecretStore(self.data_dir)
        token = store.get("discord:token")
        if not token:
            return Outcome(False, "디스코드 봇이 연결돼 있지 않아요. `연결.bat` 에서 디스코드 봇 토큰을 넣어 주세요.")
        ch = str(getattr(c, "discord_announce_channel", "") or "")
        if not ch:
            return Outcome(False, "알림을 올릴 디스코드 채널이 정해져 있지 않아요. 설정 [connect] discord_announce_channel 에 채널 ID 를 넣어 주세요.")
        if a.get("op") == "announce":
            title = ""
            if store.get_json("chzzk:token"):
                try:
                    from jarvis.remote.chzzk import ChzzkAuth, LiveSetting

                    ls = (self.live_setting_factory or (lambda: LiveSetting(ChzzkAuth(store))))()
                    title = str(ls.get().get("defaultLiveTitle", "") or "")
                except Exception as e:
                    log.info("디스코드 알림: 방송 제목 못 읽음 %s", e)
            links = "\n".join(str(x) for x in (getattr(c, "stream_links", None) or []))
            tmpl = getattr(c, "discord_announce_text", "") or "🔴 방송 시작! {title}"
            msg = tmpl.replace("{title}", title).replace("{links}", links).strip()
            if links and "{links}" not in tmpl:
                msg += "\n" + links
        else:
            msg = str(a.get("message") or "").strip()
        if not msg:
            return Outcome(False, "보낼 글이 비어 있어요.")
        if not self.gate.allow("discord_send", f"디스코드 채널({ch})에 이 글을 올릴까요? (채널 사람들에게 보여요, @부르기는 울리지 않게 보내요)\n{msg}"):
            return Outcome(False, "알겠어요, 올리지 않았어요.")
        try:
            (self.discord_sender or send_message)(token, ch, msg)
        except ValueError as e:
            return Outcome(False, str(e))
        except Exception as e:
            return Outcome(False, f"디스코드에 올리지 못했어요: {e} (봇에 그 채널 '메시지 보내기' 권한이 있는지 확인해 주세요)")
        return Outcome(True, f"디스코드에 올렸어요:\n{msg}")

    # --- 치지직 방송 설정 · 원격 켜기 --------------------------------------------------
    live_setting_factory = None   # 시험용
    wol_send = None               # 시험용

    def _do_live_setting(self, a, u, text) -> Outcome:
        """'방송 제목 ○○로 바꿔줘', '방송 카테고리 마인크래프트로 바꿔줘', '방송 태그 마크, 천마로 바꿔줘', '방송 제목 뭐야'.
        바꾸기는 시청자에게 바로 보여서 늘 먼저 묻는다."""
        from jarvis.connect.secrets import SecretStore
        from jarvis.remote.chzzk import ChzzkAuth, LiveSetting

        ls = (self.live_setting_factory or (lambda: LiveSetting(ChzzkAuth(SecretStore(self.data_dir)))))()
        try:
            cur = ls.get()
        except Exception as e:
            return Outcome(False, f"치지직 방송 설정을 못 읽었어요: {e} (`연결.bat` 치지직에서 '방송 설정 조회'·'방송 설정 변경' 권한이 필요해요)")
        cat = cur.get("category") or {}
        now = (f"지금 방송 제목: {cur.get('defaultLiveTitle', '')}\n카테고리: {cat.get('categoryValue') or '없음'}"
               + (f"\n태그: {', '.join(cur.get('tags') or [])}" if cur.get("tags") else ""))
        if a.get("op") != "set":
            return Outcome(True, now)
        field, value = a.get("field"), str(a.get("value") or "").strip()
        if not value:
            return Outcome(False, "무엇으로 바꿀지 말해 주세요. 예: 방송 제목 오늘은 마크 탐험으로 바꿔줘")
        try:
            if field == "title":
                if not self.gate.allow("live_setting_change", f"치지직 방송 제목을 바꿀까요?\n지금: {cur.get('defaultLiveTitle', '')}\n바꿀 것: {value}"):
                    return Outcome(False, "알겠어요, 바꾸지 않았어요.")
                ls.patch(defaultLiveTitle=value)
                return Outcome(True, f"방송 제목을 바꿨어요: {value}")
            if field == "tags":
                tags = [x.strip().lstrip("#") for x in re.split(r"[,，\s]+", value) if x.strip()]
                if not self.gate.allow("live_setting_change", f"치지직 방송 태그를 {', '.join(tags)} 로 바꿀까요?"):
                    return Outcome(False, "알겠어요, 바꾸지 않았어요.")
                ls.patch(tags=tags)
                return Outcome(True, f"방송 태그를 바꿨어요: {', '.join(tags)}")
            found = ls.search_category(value)
            exact = [c for c in found if c.get("categoryValue", "").replace(" ", "").lower() == value.replace(" ", "").lower()]
            pick = exact[0] if len(exact) == 1 else (found[0] if len(found) == 1 else None)
            if pick is None:
                if not found:
                    return Outcome(False, f"'{value}' 카테고리를 치지직에서 못 찾았어요.")
                return Outcome(False, f"'{value}' 로 찾은 카테고리가 여러 개예요: " + ", ".join(c.get("categoryValue", "") for c in found[:6])
                               + ". 정확한 이름으로 다시 말해 주세요.")
            if not self.gate.allow("live_setting_change", f"치지직 방송 카테고리를 '{pick.get('categoryValue')}'({pick.get('categoryType')}) 로 바꿀까요? 지금: {cat.get('categoryValue') or '없음'}"):
                return Outcome(False, "알겠어요, 바꾸지 않았어요.")
            ls.patch(categoryType=pick.get("categoryType"), categoryId=pick.get("categoryId"))
            return Outcome(True, f"방송 카테고리를 '{pick.get('categoryValue')}' 로 바꿨어요.")
        except ValueError as e:
            return Outcome(False, str(e))
        except Exception as e:
            return Outcome(False, f"치지직 방송 설정을 바꾸지 못했어요: {e}")

    def _do_wol(self, a, u, text) -> Outcome:
        """'원격 켜기 등록해줘: 방송용 PC = 00:11:22:33:44:55', '방송용 PC 켜줘' (Wake-on-LAN)."""
        import json as json_

        from jarvis.core import wol
        from jarvis.core.atomic import write_json

        f = _Path(self.data_dir or ".") / "wol.json"
        try:
            devs = json_.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            devs = {}
        if a.get("op") == "add":
            name, mac = str(a.get("name") or "").strip(), str(a.get("mac") or "")
            try:
                wol.parse_mac(mac)
            except ValueError:
                return Outcome(False, "예: 원격 켜기 등록해줘: 방송용 PC = 00:11:22:33:44:55 (켤 PC 의 MAC 주소는 그 PC 에서 'getmac' 명령으로 볼 수 있어요)")
            devs[name] = mac
            write_json(f, devs, indent=1)
            return Outcome(True, f"'{name}'({mac})을 등록했어요. '{name} 켜줘'로 켤게요. 그 PC 의 바이오스·랜카드에서 Wake-on-LAN 이 켜져 있어야 해요.")
        name = str(a.get("name") or "").strip()
        norm = lambda x: x.replace(" ", "").lower()
        hits = [k for k in devs if norm(k) == norm(name)] or [k for k in devs if norm(name) and (norm(name) in norm(k) or norm(k) in norm(name))]
        if len(hits) != 1:
            if not devs:
                return Outcome(False, "원격으로 켤 PC 가 등록돼 있지 않아요. 예: 원격 켜기 등록해줘: 방송용 PC = 00:11:22:33:44:55")
            return Outcome(False, f"어느 PC 를 켤지 모르겠어요. 등록한 것: {', '.join(devs)}")
        k = hits[0]
        if not self.gate.allow("wol_send", f"'{k}' 를 원격으로 켤게요"):
            return Outcome(False, "알겠어요, 켜지 않았어요.")
        try:
            (self.wol_send or wol.send)(devs[k])
        except OSError as e:
            return Outcome(False, f"켜는 신호를 보내지 못했어요: {e}")
        return Outcome(True, f"'{k}' 에 켜는 신호를 보냈어요. 켜졌는지는 그 PC 에서 확인해 주세요 (같은 공유기에 있어야 해요).")

    # --- 화면 글자 복사 ---------------------------------------------------------
    def _do_screen_copy(self, a, u, text) -> Outcome:
        from jarvis.core.clipboard import write_text
        from jarvis.parts.ocr import PaddleOcrReader
        from jarvis.parts.screen import ScreenWatcher, UiaReader

        words: list[str] = []
        watcher, ocr = self.reg.find(ScreenWatcher), self.reg.find(PaddleOcrReader)
        if watcher is not None and watcher.available() and ocr is not None and ocr.available():
            rgb, offset = self.reg.use(watcher).grab_full()
            words = [e.name for e in self.reg.use(ocr).call(image=rgb, offset=offset) if e.name.strip()]
        if not words:
            uia = self.reg.find(UiaReader)
            if uia is not None and uia.available():
                words = [e.name for e in self.reg.use(uia).call()["elements"] if e.name.strip()]
        if not words:
            return Outcome(False, "화면 글자를 못 읽었어요 (글자 인식 부품이 없거나 글자가 안 보여요).")
        body = "\n".join(dict.fromkeys(words))
        if not (self.clipboard_writer or write_text)(body):
            return Outcome(False, "클립보드에 넣지 못했어요.")
        return Outcome(True, f"화면 글자 {len(body.splitlines())}줄을 클립보드에 넣었어요. Ctrl+V 로 붙여 넣으면 돼요.\n" + "\n".join(body.splitlines()[:5]))

    # --- 썸네일 크기 맞추기 ------------------------------------------------------
    def _do_thumbnail(self, a, u, text) -> Outcome:
        from pathlib import Path as P_

        from jarvis.mind.convert import thumbnail

        try:
            out, info = thumbnail(P_(a.get("path", "")), bool(a.get("shorts")))
        except (OSError, ValueError) as e:
            return Outcome(False, f"썸네일을 못 만들었어요: {e}")
        kind = "쇼츠(9:16)" if a.get("shorts") else "동영상(16:9)"
        return Outcome(True, f"유튜브 {kind} 썸네일로 가운데를 맞춰 잘랐어요: {out} ({info}). 원본은 그대로예요.")

    # --- 파일 변환 --------------------------------------------------------------
    def _find_named_file(self, name: str):
        """이름만 말한 파일: 바탕 화면·다운로드·문서·사진 폴더(하위 폴더 제외)에서 그 이름이 딱 하나일 때만. (경로, 못 찾은 까닭)"""
        from pathlib import Path as P_

        from jarvis.mind.organize import downloads_dir

        base = P_(getattr(self, "home_dir", None) or P_.home())
        dirs = [base / "Desktop", base / "Documents", base / "Pictures", base / "OneDrive" / "Desktop", base / "OneDrive" / "Documents",
                P_(getattr(self.app.cfg.connect, "downloads_dir", "") or str(downloads_dir()))]
        hits = list({str(d / name): d / name for d in dirs if (d / name).is_file()}.values())
        if len(hits) == 1:
            return hits[0], ""
        if not hits:
            return None, f"'{name}' 파일을 바탕 화면·다운로드·문서·사진 폴더에서 못 찾았어요. 전체 경로로 말해 주세요 (예: D:\\사진\\{name})."
        return None, f"'{name}' 파일이 {len(hits)}곳에 있어요: " + ", ".join(str(h.parent) for h in hits) + ". 전체 경로로 말해 주세요."

    def _do_convert(self, a, u, text) -> Outcome:
        from pathlib import Path as P_

        from jarvis.mind.convert import convert

        if a.get("find"):
            p, why = self._find_named_file(str(a.get("path", "")))
            if p is None:
                return Outcome(False, why)
            a = dict(a, path=str(p))
        if not a.get("path"):   # '이 파일 png로 바꿔': 방금 다룬 파일
            last = str(getattr(self, "last_file", "") or "") or (str(self.last_files[0]) if len(self.last_files) == 1 else "")
            if not last:
                return Outcome(False, "어느 파일을 바꿀지 말해 주세요. 예: '썸네일.png jpg로 바꿔줘'")
            a = dict(a, path=last)
        self.last_file = str(a.get("path", ""))
        try:
            out = convert(P_(a.get("path", "")), a.get("fmt", ""))
        except (OSError, ValueError, RuntimeError) as e:
            return Outcome(False, f"바꾸지 못했어요: {e}")
        return Outcome(True, f"새 파일로 만들었어요: {out} (원본은 그대로예요)")

    # --- 루틴 -----------------------------------------------------------------
    def _do_routine(self, a, u, text) -> Outcome:
        from jarvis.mind import routine as rt

        d = rt.load(self.data_dir)
        op, name = a.get("op"), rt.norm(a.get("name", ""))
        if op == "create":
            from jarvis.mind.plan import _finish

            steps = [_finish(s) for s in rt.split_body(a.get("body", ""))]   # '거실 불 끄' -> '거실 불 꺼줘'
            if not steps:
                return Outcome(False, "루틴에 넣을 일을 못 찾았어요. 예: 방송 시작 루틴 만들어줘: OBS 장면 대기 화면으로 바꾸고, 방송 준비 점검해줘")
            unclear = [s for s in steps if rule_understand(s)["intent"] in ("chat", "feedback")]
            d["routines"][name] = steps
            if a.get("phrase"):   # '퇴근이라고 하면 ~': 그 말만 하면 실행
                d.setdefault("phrases", {})[name] = True
            rt.save(self.data_dir, d)
            msg = f"'{name}' 루틴을 만들었어요 ({len(steps)}단계):\n" + "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1))
            if unclear:
                msg += "\n이 단계는 제가 할 일로 바로 알아듣지 못해서, 실행할 때 언어 모델에게 다시 물어봐요: " + ", ".join(unclear)
            how = f"이제 '{name}'이라고만 하셔도" if a.get("phrase") else f"'{name} 루틴 실행해줘'로"
            return Outcome(True, msg + f"\n{how} 한 번에 할게요 (지금은 하지 않았어요). 보내기·지우기 같은 단계는 그때마다 물어봐요.")
        if op == "add_step":
            if name not in d["routines"]:
                return Outcome(False, f"'{name}' 루틴이 없어요.")
            step = re.sub(r"\s*(하기|열기|켜기|끄기)$", lambda m_: {"하기": " 해줘", "열기": " 열어줘", "켜기": " 켜줘", "끄기": " 꺼줘"}[m_.group(1).strip()], str(a.get("step", "")).strip())
            d["routines"][name] = d["routines"][name] + [step]
            rt.save(self.data_dir, d)
            return Outcome(True, f"'{name}' 루틴 {len(d['routines'][name])}번째 단계로 넣었어요: {step}\n" + " → ".join(d["routines"][name]))
        if op == "save_last":
            if not name:
                return Outcome(False, "루틴 이름을 같이 말해 주세요. 예: '방금 한 거 퇴근 루틴으로 저장해줘'")
            steps = list(getattr(self, "last_steps", None) or [])
            ctx = getattr(self, "last_ctx", None)
            if not steps and ctx:
                steps = [ctx[2]]
            if not steps:
                return Outcome(False, "방금 한 일이 없어서 저장할 게 없어요.")
            d["routines"][name] = steps
            rt.save(self.data_dir, d)
            return Outcome(True, f"'{name}' 루틴으로 저장했어요 ({len(steps)}단계): " + " → ".join(steps))
        if op in ("trigger", "untrigger"):
            exe = rt.program_exe(a.get("program", ""))
            if not exe:
                return Outcome(False, f"'{a.get('program')}' 가 어느 프로그램인지 몰라요. 'obs64.exe 켜지면 ...'처럼 실행 파일 이름으로 말해 주세요.")
            if op == "untrigger":
                ok = rt.remove_trigger(self.data_dir, exe)
                return Outcome(ok, f"{exe} 가 켜져도 이제 루틴을 안 해요." if ok else f"{exe} 에 걸어 둔 루틴이 없어요.")
            if name not in d["routines"]:
                return Outcome(False, f"'{name}' 루틴이 아직 없어요. 먼저 '{name} 루틴 만들어줘: ...'로 만들어 주세요.")
            rt.add_trigger(self.data_dir, exe, name)
            return Outcome(True, f"{exe} 가 켜지면 '{name}' 루틴을 실행할게요 (자비스가 켜져 있을 때, 15초 안에). "
                                 "루틴 안에서 묻는 단계는 그때 채팅 창에서 물어봐요.")
        if op == "triggers":
            tr = d.get("triggers", [])
            return Outcome(True, "자동 루틴:\n" + "\n".join(f"- {x['process']} 켜지면 → {x['routine']}" for x in tr) if tr else "자동 루틴이 없어요.")
        if op == "show":   # '방송 루틴 뭐 해': 그 루틴 단계만 보여 줌 (돌리지 않음)
            near = [n for n in d["routines"] if n == name] or [n for n in d["routines"] if name and (name in n or n in name)]
            if len(near) != 1:
                return Outcome(False, f"'{name}' 루틴이 없어요." + (f" 있는 루틴: {', '.join(d['routines'])}" if d["routines"] else ""))
            return Outcome(True, f"'{near[0]}' 루틴: {' → '.join(d['routines'][near[0]])} (돌리려면 '{near[0]} 루틴 실행')")
        if op == "list":
            if not d["routines"]:
                return Outcome(True, "만든 루틴이 없어요.")
            return Outcome(True, "루틴:\n" + "\n".join(f"- {n}: {' → '.join(s)}" for n, s in d["routines"].items()))
        if op == "remove":
            if name not in d["routines"]:
                return Outcome(False, f"'{name}' 루틴이 없어요.")
            d.setdefault("removed", []).append({"name": name, "steps": d["routines"].pop(name)})
            rt.save(self.data_dir, d)
            return Outcome(True, f"'{name}' 루틴을 뺐어요 (기록은 남겨 둬요).")
        steps = d["routines"].get(name)
        if steps is None:
            near = [n for n in d["routines"] if name in n or n in name]
            if len(near) == 1:
                name, steps = near[0], d["routines"][near[0]]
            else:
                return Outcome(False, f"'{name}' 루틴이 없어요." + (f" 있는 루틴: {', '.join(d['routines'])}" if d["routines"]
                                                                   else f" '{name} 루틴 만들어줘: 거실 불 끄고 에어컨 꺼'처럼 먼저 만들어 주세요."))
        return Outcome(True, self.run_steps(list(steps), f"'{name}' 루틴 {len(steps)}단계를 차례로 할게요."))

    # --- 프로젝트 백업 ---------------------------------------------------------
    def _do_backup(self, a, u, text) -> Outcome:
        from pathlib import Path as P_

        from jarvis.mind.backup import backup

        c = self.app.cfg.connect
        folder = a.get("folder") or (c.plugin_project if re.search(r"플러그인", text) else "")
        if not folder:
            return Outcome(False, "어느 폴더를 백업할지 말해 주세요. 예: D:\\dev\\TowerCore 백업해줘")
        dest = P_(getattr(c, "backup_dir", "") or P_(self.data_dir or ".") / "project_backups")
        try:
            out, n, size = backup(P_(folder), dest)
        except OSError as e:
            return Outcome(False, f"백업하지 못했어요: {e}")
        return Outcome(True, f"{folder} 를 백업했어요: {out} (파일 {n}개, 원래 {size / 2**20:.1f}MB). 빌드 폴더는 뺐고, 원본과 예전 백업은 그대로예요.")

    # --- 오늘 활동 -------------------------------------------------------------
    def _do_activity(self, a, u, text) -> Outcome:
        from jarvis.mind.screenlog import day_summary

        if a.get("week"):   # '이번 주에 뭐 했어': 월요일부터 오늘까지 남은 날만
            from datetime import date as d_

            parts = [day_summary(self.memory, days_ago=k) for k in range(d_.today().weekday(), -1, -1)]
            parts = [p for p in parts if "활동이 없어요" not in p]
            return Outcome(True, "\n".join(parts) if parts else "이번 주에 남긴 화면 활동이 없어요 ('보고 배우기'가 켜져 있어야 남아요).")
        return Outcome(True, day_summary(self.memory, days_ago=int(a.get("days_ago") or 0)))

    # --- 방송 공지 초안 ---------------------------------------------------------
    def _do_notice(self, a, u, text) -> Outcome:
        """'다음 주 방송 공지 써줘', '금요일 휴방 공지 초안'. 말씀하신 것·일정에 있는 것만으로 쓰고, 어디에도 올리지 않음."""
        from datetime import datetime as dt_
        from datetime import timedelta as td_

        lang = self._part(Kind.LANGUAGE)
        if lang is None:
            return Outcome(False, "공지를 쓰려면 언어 부품(Ollama)이 켜져 있어야 해요.")
        ctx = ["[정결 님이 말한 것]", text]
        cal = self._part(Kind.CALENDAR)
        if cal is not None:
            try:
                now = dt_.now()
                evs = cal.call(op="events", start=now, end=now + td_(days=7))["items"]
                evs = [e for e in evs if re.search(r"(방송|뱅온|휴방|합방|콘텐츠)", e.get("title", ""))]
                if evs:
                    ctx.append("[다음 7일 일정 중 방송 관련]")
                    ctx += [f"- {dt_.fromisoformat(e['start']):%m/%d(%a) %H:%M} {e['title']}" for e in evs[:10]]
            except Exception as e:
                log.info("공지: 일정 못 봄 %s", e)
        facts = list(self.memory.facts("방송", k=5))
        if facts:
            ctx += ["[정결 님에 대해 아는 것]", *facts]
        draft = str(lang.call(mode="chat", private=True, context="\n".join(ctx),
                              text="방송 커뮤니티에 올릴 짧은 공지 초안을 한국어로 써. 위에 있는 날짜·시간·내용만 쓰고, "
                                   "없는 건 지어내지 말고 [시간], [내용]처럼 빈칸으로 남겨. 이모지는 두세 개만."))
        return Outcome(True, "공지 초안이에요. 어디에도 올리지 않았어요. 빈칸이 있으면 채워서 쓰세요.\n\n" + draft)

    # --- 환율 -----------------------------------------------------------------
    fx_get = None   # 시험용

    def _do_fx(self, a, u, text) -> Outcome:
        from jarvis.mind.fx import answer

        try:
            out = answer(a.get("text") or text, self.fx_get)
        except Exception as e:
            return Outcome(False, f"환율을 못 받아 왔어요: {e}")
        return Outcome(bool(out), out or "어떤 돈을 바꿀지 못 알아들었어요. 예: 100달러는 몇 원이야")

    # --- 목소리 ---------------------------------------------------------------
    def _do_voice(self, a, u, text) -> Outcome:
        """'남자 목소리로 바꿔줘', '기본 목소리로', '더 빠르게 말해', '목소리 목록'. 바꾼 값은 tuned.toml 에 남김."""
        from jarvis.config import save_tuned
        from jarvis.parts.speak import EDGE_KO

        p = self.app.cfg.parts
        op = a.get("op", "list")

        def restart_speaker():
            for part in list(self.reg.running()):
                if part.kind == Kind.SPEAK:
                    part.stop()

        if op == "speed":
            p.tts_speed = round(max(0.5, min(2.0, (p.tts_speed or 1.0) + float(a.get("delta", 0.2)))), 2)
            save_tuned(self.app.cfg, {"parts": {"tts_speed": p.tts_speed}})
            return Outcome(True, f"말 빠르기를 {p.tts_speed} 배로 바꿨어요.")
        if op == "set":
            if a.get("engine") == "windows":
                p.tts_engine, p.tts_voice = "windows", ""
                save_tuned(self.app.cfg, {"parts": {"tts_engine": "windows", "tts_voice": ""}})
                restart_speaker()
                return Outcome(True, "윈도우 기본 목소리로 바꿨어요. 말할 글이 PC 밖으로 나가지 않아요.")
            who = a.get("who") or "여자"
            if not self.gate.allow("voice_online", f"Edge {who} 목소리는 자연스럽지만, 자비스가 말할 글이 Microsoft 서버로 가요. 바꿀까요?"):
                return Outcome(False, "알겠어요, 지금 목소리 그대로 둘게요.")
            p.tts_engine, p.tts_voice = "edge", EDGE_KO[who]
            save_tuned(self.app.cfg, {"parts": {"tts_engine": "edge", "tts_voice": EDGE_KO[who]}})
            restart_speaker()
            return Outcome(True, f"Edge {who} 목소리({EDGE_KO[who]})로 바꿨어요. 인터넷이 끊기면 말을 못 해요. '기본 목소리로'로 되돌릴 수 있어요.")
        if op == "test":
            sp = self._part(Kind.SPEAK)
            if sp is None:
                return Outcome(False, "말하기 부품이 없어요.")
            sp.call(text="안녕하세요, 자비스예요. 이 목소리 어떠세요?")
            return Outcome(True, "지금 목소리로 한 번 말해 봤어요.")
        lines = [f"지금: {p.tts_engine} {p.tts_voice or '(기본)'} , 빠르기 {p.tts_speed}배",
                 "Edge 온라인 목소리 (말할 글이 Microsoft 서버로 감): 여자 " + EDGE_KO["여자"] + ", 남자 " + EDGE_KO["남자"]]
        from jarvis.parts.speak import WindowsSpeak

        ws = self.reg.find(WindowsSpeak)
        if ws is not None and ws.available():
            try:
                lines.append("이 PC 윈도우 목소리: " + ", ".join(self.reg.use(ws).voices()))
            except Exception as e:
                lines.append(f"윈도우 목소리 목록을 못 읽었어요: {e}")
        lines.append("'남자 목소리로 바꿔줘', '기본 목소리로', '더 빠르게 말해' 처럼 말해 주세요.")
        return Outcome(True, "\n".join(lines))

    # --- 녹화 폴더 ------------------------------------------------------------
    def _do_recordings(self, a, u, text) -> Outcome:
        """'녹화 폴더 용량 얼마나 돼', 'E:\\녹화백업 으로 30일 지난 녹화 옮겨줘'. 옮기기만 (지우지 않음), 먼저 묻기."""
        import shutil as sh_
        from datetime import datetime as dt_
        from pathlib import Path as P_

        from jarvis.mind import organize as org

        rec_dir, where = self._record_dir()
        files = org.recordings(rec_dir)
        if a.get("op") != "move":
            if not files:
                return Outcome(True, f"녹화 폴더({rec_dir}, {where})에 영상이 없어요.")
            total = sum(f.stat().st_size for f in files) / 2**30
            free = sh_.disk_usage(rec_dir).free / 2**30
            old = dt_.fromtimestamp(files[0].stat().st_mtime)
            return Outcome(True, f"녹화 {len(files)}개, 모두 {total:.1f}GB 예요 ({rec_dir}). 가장 오래된 건 {old:%Y-%m-%d}, "
                                 f"드라이브 남은 공간 {free:.0f}GB. 'E:\\녹화백업 으로 30일 지난 녹화 옮겨줘'처럼 옮길 수 있어요.")
        dest = a.get("dest") or getattr(self.app.cfg.connect, "record_archive_dir", "")
        if not dest:
            return Outcome(False, "어디로 옮길지 폴더를 말해 주세요. 예: E:\\녹화백업 으로 30일 지난 녹화 옮겨줘")
        moves = org.plan_old_recordings(rec_dir, P_(dest), float(a.get("older_days") or 30))
        if not moves:
            return Outcome(True, f"{a.get('older_days') or 30}일보다 오래된 녹화가 없어요.")
        size = sum(s.stat().st_size for s, _ in moves) / 2**30
        if not self.gate.allow("organize_files", f"{rec_dir} 의 오래된 녹화 {len(moves)}개({size:.1f}GB)를 {dest} 로 옮길까요? 지우지는 않아요."):
            return Outcome(False, "알겠어요, 옮기지 않았어요.")
        n, errs, _ = org.apply(moves, P_(self.data_dir or ".") / "organize_logs")
        msg = f"녹화 {n}개({size:.1f}GB)를 {dest} 로 옮겼어요. '정리 되돌려줘'로 되돌릴 수 있어요."
        if errs:
            msg += f"\n못 옮긴 것 {len(errs)}개: " + "; ".join(errs[:5])
        return Outcome(n > 0, msg)

    # --- 방송 준비 점검 --------------------------------------------------------
    def _do_stream_prep(self, a, u, text) -> Outcome:
        """'방송 준비해줘': 바꾸지는 않고 확인만 해서 문제를 알려 줌."""
        import shutil as sh_
        from datetime import datetime as dt_
        from datetime import timedelta as td_

        from jarvis.connect.secrets import SecretStore

        ok, warn = [], []
        obs = self._part(Kind.STREAM)
        if obs is None:
            warn.append("OBS 연결 부품이 없어요 (`연결.bat` 8번)")
        else:
            try:
                st = obs.call(op="status")
                ok.append(f"OBS 켜져 있음, 지금 장면 '{st.get('scene', '')}'" + (" (이미 방송 중)" if st.get("streaming") else ""))
                for name, muted in obs.call(op="mics").get("mics", []):
                    (warn if muted else ok).append(f"마이크 '{name}' " + ("음소거돼 있어요" if muted else "켜져 있음"))
            except Exception as e:
                warn.append(f"OBS 에 붙지 못했어요 (OBS 가 꺼져 있거나 WebSocket 서버가 꺼짐): {e}")
        try:
            rec_dir, _ = self._record_dir()
            free = sh_.disk_usage(rec_dir if rec_dir.exists() else rec_dir.anchor or "/").free / 2**30
            (ok if free >= 30 else warn).append(f"녹화 드라이브 남은 공간 {free:.0f}GB" + ("" if free >= 30 else " (30GB 아래, 긴 녹화가 끊길 수 있어요)"))
        except Exception as e:
            warn.append(f"녹화 드라이브 공간을 못 봤어요: {e}")
        store = SecretStore(self.data_dir)
        ch = getattr(self.app, "chzzk", None)
        if ch is not None:
            (ok if ch.connected else warn).append("치지직 채팅 " + ("받는 중" if ch.connected else f"연결 안 됨 ({ch.last_error or '연결 중'})"))
        elif store.get_json("chzzk:token"):
            warn.append("치지직은 연결해 두셨는데 채팅 받기가 꺼져 있어요 (방송을 시작하면 자동으로 켜요)")
        if self.app.cfg.connect.youtube_channel_id and not store.get("youtube:key"):
            warn.append("유튜브 채널 ID 는 있는데 API 키가 없어요 (`연결.bat` 11번)")
        c = self.app.cfg.connect
        info = []
        if c.mc_server_dir or c.mc_plugins_dir:   # 마크 서버를 쓰시는 경우만 (켜져 있는지만, 바꾸지 않음)
            from jarvis.remote.mcping import status

            try:
                st = status(c.mc_host, int(c.mc_game_port), connect=self.mc_ping_connect)
                ok.append(f"마크 서버 켜져 있음 (접속 {st['online']}/{st['max']}명, {st['version']})")
            except (OSError, ValueError):
                info.append(f"마크 서버({c.mc_host}:{c.mc_game_port})는 꺼져 있어요. 마크 방송이면 켜 주세요")
        try:
            from jarvis.mind.serverbrief import mclog_line, zabbix_line

            for s in (mclog_line(self.app), zabbix_line(self.app)):
                if s and not s.endswith("열린 문제 없어요"):
                    info.append(s)
        except Exception as e:
            log.info("방송 준비: 서버 줄 실패 %s", e)
        lw = getattr(self.app, "livewatch", None)
        if lw is not None and lw.game.on:
            ok.append(f"게임 모드 켜져 있음 (자비스 그래픽 메모리 {self.app.guard.vram_limit / 1024:.1f}GB 까지)")
        up = self.memory.upcoming_reminders((dt_.now() + td_(hours=6)).timestamp())
        if up:
            ok.append("6시간 안 알림: " + ", ".join(f"{dt_.fromtimestamp(d):%H:%M} {t}" for d, t in up[:3]))
        head = "방송 준비 점검이에요. " + (f"확인할 것 {len(warn)}개." if warn else "문제 없어 보여요.")
        return Outcome(True, "\n".join([head] + [f"⚠ {w}" for w in warn] + [f"✓ {o}" for o in ok] + [f"· {x}" for x in info]))

    # --- 마크 플러그인 빌드·올리기 ------------------------------------------------
    plugin_run = None   # 시험용 (subprocess.run 대신)

    def _do_plugin(self, a, u, text) -> Outcome:
        """'플러그인 빌드해줘', '플러그인 빌드해서 서버에 올려줘', 'D:\\dev\\TowerCore 플러그인 빌드'. 실행·복사 전에 묻는다."""
        from pathlib import Path as P_

        from jarvis.mind import plugin as pl

        c = self.app.cfg.connect
        if a.get("op") == "list":
            from jarvis.mind import pluginyml

            if not c.mc_plugins_dir:
                return Outcome(False, "서버 plugins 폴더를 몰라요. 설정 `[connect] mc_plugins_dir` 에 넣어 주세요 (예: D:\\server\\plugins).")
            return Outcome(True, pluginyml.server_plugins(P_(c.mc_plugins_dir)))
        folder = a.get("folder") or c.plugin_project
        if folder and P_(folder).name.lower().endswith("plugin.yml") and "src" in P_(folder).parts:
            parts = P_(folder).parts   # ...\프로젝트\src\main\resources\plugin.yml -> 프로젝트
            folder = str(P_(*parts[: len(parts) - 1 - parts[::-1].index("src")]))
        if not folder:
            return Outcome(False, "어느 프로젝트 폴더인지 몰라요. 예: 'D:\\dev\\TowerCore 플러그인 빌드해줘' (한 번 말하면 기억해요)")
        proj = P_(folder)
        if not proj.is_dir():
            return Outcome(False, f"폴더가 없어요: {proj}")
        if a.get("folder"):
            c.plugin_project = str(proj)
            self.memory.remember_fact(f"마크 플러그인 프로젝트 폴더: {proj}")
        lines = []
        op = a.get("op", "build")
        if op == "check":
            from jarvis.mind import pluginyml

            kind, probs = pluginyml.check_project(proj)
            if not probs:
                return Outcome(True, f"{proj.name} 의 {kind} 를 봤는데 고칠 곳이 없어요 (꼭 있어야 하는 값, main 클래스 파일, getCommand 명령어 이름).")
            return Outcome(True, f"{proj.name} 플러그인 설정에서 살펴볼 것 {len(probs)}개:\n" + "\n".join(f"- {p}" for p in probs))
        if op in ("build", "both"):
            cmd = pl.build_command(proj)
            if cmd is None:
                return Outcome(False, f"{proj} 에서 빌드 방법(gradlew, build.gradle, pom.xml)을 못 찾았거나 gradle/mvn 이 설치돼 있지 않아요.")
            if not self.gate.allow("run_command", f"{proj} 에서 `{' '.join(P_(cmd[0]).name if i == 0 else x for i, x in enumerate(cmd))}` 로 빌드할까요?"):
                return Outcome(False, "알겠어요, 빌드하지 않았어요.")
            ok, log_ = pl.build(proj, cmd, run=self.plugin_run)
            try:
                from jarvis.mind import pluginyml

                _, probs = pluginyml.check_project(proj)
            except Exception:
                probs = []
            note = ("\nplugin.yml 에서 살펴볼 것: " + "; ".join(probs)) if probs else ""
            if not ok:
                return Outcome(False, "빌드가 실패했어요:\n" + log_ + note)
            lines.append("빌드 성공." + note)
        jar = pl.find_jar(proj)
        if jar is None:
            return Outcome(False, " ".join(lines) + " 만들어진 jar 를 build/libs 나 target 에서 못 찾았어요.")
        lines.append(f"jar: {jar.name}")
        if op in ("deploy", "both"):
            if not c.mc_plugins_dir:
                return Outcome(False, "\n".join(lines) + "\n서버 plugins 폴더를 몰라요. jarvis.toml 의 [connect] mc_plugins_dir 에 넣어 주세요.")
            dest = P_(c.mc_plugins_dir)
            if not self.gate.allow("deploy_plugin", f"{jar.name} 을(를) {dest} 에 넣을까요? 같은 플러그인의 예전 jar 는 지우지 않고 백업 폴더로 옮겨요."):
                return Outcome(False, "\n".join(lines) + "\n서버에는 올리지 않았어요.")
            try:
                target, moved = pl.deploy(jar, dest, P_(self.data_dir or ".") / "plugin_backups")
            except OSError as e:
                return Outcome(False, "\n".join(lines) + f"\n올리지 못했어요: {e}")
            lines.append(f"{target} 에 넣었어요." + (f" 예전 것 {len(moved)}개는 백업 폴더로 옮겼어요 ({moved[0].parent})." if moved else ""))
            lines.append("서버를 다시 켜야 적용돼요 (/reload 는 플러그인이 꼬일 수 있어서 하지 않았어요).")
        return Outcome(True, "\n".join(lines))

    # --- 화면 글자 번역 -------------------------------------------------------
    def _do_screen_translate(self, a, u, text) -> Outcome:
        """'화면 번역해줘': 화면 글자를 읽어(글자 인식, 없으면 윈도우 화면 구조) 한국어로."""
        from jarvis.parts.ocr import PaddleOcrReader
        from jarvis.parts.screen import OllamaVision, ScreenWatcher, UiaReader

        lang = self._part(Kind.LANGUAGE)
        words: list[str] = []
        watcher, ocr = self.reg.find(ScreenWatcher), self.reg.find(PaddleOcrReader)
        if watcher is not None and watcher.available() and ocr is not None and ocr.available():
            rgb, offset = self.reg.use(watcher).grab_full()
            words = [e.name for e in self.reg.use(ocr).call(image=rgb, offset=offset) if e.name.strip()]
        if not words:
            uia = self.reg.find(UiaReader)
            if uia is not None and uia.available():
                words = [e.name for e in self.reg.use(uia).call()["elements"] if e.name.strip()]
        if words:
            if lang is None:
                return Outcome(False, "화면 글자는 읽었지만 번역할 언어 부품(Ollama)이 꺼져 있어요.")
            body = "\n".join(dict.fromkeys(words))[:4000]
            return Outcome(True, str(lang.call(mode="chat", private=True, context="[화면 글자]\n" + body,
                                                text="화면 글자를 자연스러운 한국어로 번역해. 이미 한국어인 줄은 빼고, 원문에 없는 내용은 쓰지 마.")))
        vision = self.reg.find(OllamaVision)
        if watcher is not None and watcher.available() and vision is not None and vision.available():
            png = self.reg.use(watcher).call(force=True)
            return Outcome(True, str(self.reg.use(vision).call(png=png, question="화면에 보이는 외국어 글자를 한국어로 번역해 줘. 없는 글은 지어내지 마.")))
        return Outcome(False, "화면 글자를 읽을 부품(화면 보기·글자 인식)이 이 PC에 없어요.")

    # --- 다운로드 폴더 정리 ------------------------------------------------------
    downloads_folder = None   # 시험용

    def _do_organize(self, a, u, text) -> Outcome:
        """'다운로드 폴더 정리해줘': 종류별 하위 폴더로 옮기기만 (지우지 않음). 옮기기 전에 묻는다."""
        from pathlib import Path as P_

        from jarvis.mind import organize as org

        logs = P_(self.data_dir or ".") / "organize_logs"
        if a.get("op") == "undo":
            if not self.gate.allow("organize_undo", "마지막 폴더 정리를 되돌릴까요? (옮긴 파일을 원래 자리로)"):
                return Outcome(False, "알겠어요, 그대로 둘게요.")
            n, errs = org.undo_last(logs)
            return Outcome(n > 0, f"{n}개를 원래 자리로 되돌렸어요." + ("\n" + "\n".join(errs[:5]) if errs else ""))
        skip: tuple = ()
        if a.get("folder") == "desktop":   # '바탕화면 정리해': 바로 가기(.lnk·.url)는 그대로 두고 파일만 종류별로
            from jarvis.parts.control import resolve_folder

            folder = P_(self.desktop_folder) if getattr(self, "desktop_folder", None) else P_(resolve_folder("바탕화면") or ".")
            skip = (".lnk", ".url")
        else:
            folder = P_(self.downloads_folder) if self.downloads_folder else org.downloads_dir()
        moves = org.plan(folder, older_days=float(a.get("older_days") or 0), skip=skip)
        if not moves:
            return Outcome(True, f"{folder} 에 옮길 파일이 없어요 (받는 중이거나 10분 안에 바뀐 파일은 건드리지 않아요).")
        q = f"{folder} 의 파일 {len(moves)}개를 종류별 폴더로 옮길까요? ({org.summary(moves)}) 지우지는 않아요."
        if not self.gate.allow("organize_files", q):
            return Outcome(False, "알겠어요, 옮기지 않았어요.")
        n, errs, _ = org.apply(moves, logs)
        msg = f"{n}개를 옮겼어요 ({org.summary(moves)}). '정리 되돌려줘'로 원래대로 돌릴 수 있어요."
        if errs:
            msg += f"\n못 옮긴 것 {len(errs)}개: " + "; ".join(errs[:5])
        return Outcome(n > 0, msg)

    # --- 하루 마무리 ----------------------------------------------------------
    def _do_evening(self, a, u, text) -> Outcome:
        from jarvis.mind.evening import evening

        return Outcome(True, evening(self.app))

    # --- 집중 타이머 ----------------------------------------------------------
    def _do_focus(self, a, u, text) -> Outcome:
        """'25분 집중', '뽀모도로 시작', '집중 그만'. 끝날 때마다 알림(타이머와 같은 방식), 집중 중엔 먼저 말 걸지 않음."""
        import time as time_

        from jarvis.mind.understand import focus_args

        if not a.get("op"):
            a = focus_args(text)
        app = self.app
        f = getattr(app, "focus", None) or {}
        now = time_.time()
        active = f.get("until", 0) > now
        if a["op"] == "stop":
            if not active:
                return Outcome(True, "집중 시간이 켜져 있지 않아요.")
            for rid in f.get("ids", []):
                self.memory.cancel_reminder(rid)
            app.focus = None
            if not f.get("ids"):
                return Outcome(True, "방해 금지를 풀었어요. 다시 먼저 말 걸 수 있어요.")
            return Outcome(True, "집중 시간을 끝냈어요. 남은 알림도 껐어요.")
        if a["op"] == "quiet":   # 방해 금지: 먼저 말 거는 것만 멈춤 (타이머·알람은 울림)
            mins = max(1, min(24 * 60, int(a.get("minutes", 60))))
            app.focus = {"until": now + mins * 60, "ids": []}
            from datetime import datetime as dt_

            return Outcome(True, f"{dt_.fromtimestamp(now + mins * 60):%H:%M}까지 {mins}분 동안 먼저 말 걸지 않을게요. "
                                 "타이머·알람은 그대로 울려요. 일찍 풀려면 '방해 금지 꺼줘'라고 해 주세요.")
        if a["op"] == "status":
            if not active:
                return Outcome(True, "집중 시간이 켜져 있지 않아요.")
            nxt = min((d for d in f.get("dues", []) if d > now), default=f["until"])
            return Outcome(True, f"다음 알림까지 {int((nxt - now) // 60)}분 {int((nxt - now) % 60)}초, 모두 끝나는 건 "
                                 f"{__import__('datetime').datetime.fromtimestamp(f['until']):%H:%M} 이에요.")
        if active:
            return Outcome(False, "이미 집중 시간 중이에요. '집중 그만'으로 끝낸 뒤 다시 시작해 주세요.")
        work, rest, cycles = max(1, int(a.get("work", 25))), max(1, int(a.get("rest", 5))), max(1, min(12, int(a.get("cycles", 4))))
        t, ids, dues = now, [], []
        for i in range(1, cycles + 1):
            t += work * 60
            last = i == cycles
            msg = f"집중 {i}번째 끝! " + ("다 했어요. 길게 쉬세요." if last else f"{rest}분 쉬세요.")
            ids.append(self.memory.add_reminder(t, msg))
            dues.append(t)
            if not last:
                t += rest * 60
                ids.append(self.memory.add_reminder(t, f"쉬는 시간 끝, 집중 {i + 1}번째 시작해요."))
                dues.append(t)
        app.focus = {"ids": ids, "dues": dues, "until": t}
        return Outcome(True, f"{work}분 집중 + {rest}분 휴식을 {cycles}번 할게요. 끝날 때마다 알려 드리고, 그동안 먼저 말 걸지 않을게요. "
                             f"모두 {__import__('datetime').datetime.fromtimestamp(t):%H:%M} 에 끝나요.")

    # --- 계산·단위 ------------------------------------------------------------
    def _do_calc(self, a, u, text) -> Outcome:
        from jarvis.mind.calc import calculate, convert, fmt, money

        mo = money(text)
        if mo:
            return Outcome(True, mo)
        tm_ = re.fullmatch(r"\s*(?:(\d+)\s*시간\s*)?(?:(\d+)\s*분\s*)?(더하기|\+|빼기|-)\s*(?:(\d+)\s*시간\s*)?(?:(\d+)\s*분\s*)?(?:은|는|이|가)?\s*(몇\s*시간|얼마|몇\s*분|뭐야|계산\S*)?\s*[?？]?\s*", text)
        if tm_ and (tm_.group(1) or tm_.group(2)) and (tm_.group(4) or tm_.group(5)):   # '2시간 30분 더하기 45분': 시간 더하고 빼기 (전에는 '2 30 + 45'로 계산하다 틀렸음)
            m1 = int(tm_.group(1) or 0) * 60 + int(tm_.group(2) or 0)
            m2 = int(tm_.group(4) or 0) * 60 + int(tm_.group(5) or 0)
            tot = m1 + m2 if tm_.group(3) in ("더하기", "+") else m1 - m2
            sign, tot = ("-" if tot < 0 else ""), abs(tot)
            hm = " ".join(x for x in ((f"{tot // 60}시간" if tot // 60 else ""), (f"{tot % 60}분" if tot % 60 or not tot // 60 else "")) if x)
            return Outcome(True, f"{sign}{hm}이에요 (모두 {sign}{tot}분).")
        c = calculate(text)
        if c is not None:
            expr, v = c
            if v is None:
                return Outcome(False, f"{expr} 는 계산할 수 없어요 (0으로 나누기 같은 경우).")
            if re.search(r"\d\s*(명|사람)", text) and re.search(r"(나누|나눠|엔빵|n빵|더치)", text, re.I) and re.search(r"(원|만|천)", text):
                import math as _m

                return Outcome(True, f"한 사람당 {fmt(round(v, 2))}원이에요. 원 단위로 올리면 {_m.ceil(v):,}원, 100원 단위로 올리면 {_m.ceil(v / 100) * 100:,}원. ({' '.join(expr.split())})")
            return Outcome(True, f"{fmt(v)} 이에요. ({' '.join(expr.split())})")
        out = convert(text)
        if out:
            return Outcome(True, out)
        return Outcome(False, "계산할 식이나 바꿀 단위를 못 찾았어요. 예: 3만의 10%, 10마일은 몇 킬로미터")

    # --- 방송 요약 ------------------------------------------------------------
    def _do_stream_report(self, a, u, text) -> Outcome:
        from jarvis.mind.streamreport import last_report, report_text, stream_numbers

        lw = getattr(self.app, "livewatch", None)
        if lw is not None and lw.stream.live and lw.stream.started_at:
            return Outcome(True, "(방송 중, 지금까지)\n" + report_text(stream_numbers(self.app, lw.stream.started_at)))
        n = last_report(self.data_dir)
        if n is None:
            return Outcome(True, "아직 요약한 방송이 없어요. 자비스를 켜 둔 채 OBS 로 방송하면 끝날 때 요약해 드려요.")
        _st = __import__("datetime").datetime.fromtimestamp(n["start"])
        when = f"{_st:%m}월 {_st:%d}일 {_st:%H:%M}"   # 날짜 꼴에 한글을 넣으면 윈도우 strftime 이 오류 (GitHub 윈도우 시험에서 봄)
        return Outcome(True, f"마지막 방송 ({when} 시작)\n" + report_text(n))

    # --- 마인크래프트 서버 ------------------------------------------------------
    rcon_factory = None   # 시험용

    def _do_minecraft(self, a, u, text) -> Outcome:
        """'마크 서버 접속자 누구야', '마크 서버에 /time set day 보내줘'. 보기만 하는 명령 말고는 먼저 묻는다."""
        from jarvis.connect.secrets import SecretStore
        from jarvis.mind.understand import minecraft_args
        from jarvis.remote.rcon import Rcon, is_read_only, strip_colors

        if not a.get("op"):
            a = minecraft_args(text)
        c = self.app.cfg.connect
        if a.get("op") in ("log", "logwatch_on", "logwatch_off"):
            return self._mc_log(a["op"], c, int(a.get("day") or 0))
        if a.get("op") in ("backup", "backup_list"):
            return self._mc_backup(a["op"], c)
        pw = SecretStore(self.data_dir).get("mc:rcon")
        if a.get("host") or (not pw and a.get("op") in ("status", "players")):
            out = self._mc_ping(a.get("host") or c.mc_host, a.get("port") or getattr(c, "mc_game_port", 25565))
            if not pw and not a.get("host"):
                out.text += "\n(RCON 비밀번호가 없어서 접속 포트로만 봤어요. 명령을 보내려면 `연결.bat` 12번에서 RCON 을 넣어 주세요.)"
            return out
        if not pw:
            return Outcome(False, "마크 서버 RCON 비밀번호가 없어요. `연결.bat` 12번에서 넣어 주세요.")
        r = (self.rcon_factory or Rcon)(c.mc_host, c.mc_port, pw)
        try:
            op = a["op"]
            if op == "players":
                return Outcome(True, strip_colors(r.command("list")))
            if op == "status":
                lst = strip_colors(r.command("list"))
                tps = strip_colors(r.command("tps"))
                if "unknown" in tps.lower() or "알 수 없" in tps:
                    tps = ""   # 바닐라 서버엔 tps 명령이 없음
                return Outcome(True, f"마크 서버 켜져 있어요. {lst}" + (f"\n{tps}" if tps else ""))
            cmd = str(a.get("cmd") or "").strip().lstrip("/")
            if not cmd:
                return Outcome(False, "어떤 명령을 보낼지 말해 주세요. 예: 마크 서버에 /time set day 보내줘")
            if not is_read_only(cmd) and not self.gate.allow("mc_command", f"마크 서버({c.mc_host}:{c.mc_port})에 `/{cmd}` 를 보낼까요?"):
                return Outcome(False, "알겠어요, 보내지 않았어요.")
            out = strip_colors(r.command(cmd)).strip()
            return Outcome(True, f"`/{cmd}` 보냈어요." + (f"\n서버 답: {out}" if out else ""))
        except (OSError, RuntimeError) as e:
            return Outcome(False, f"마크 서버에 붙지 못했어요 ({c.mc_host}:{c.mc_port}): {e}")
        finally:
            r.close()

    def _mc_backup(self, op: str, c) -> Outcome:
        """마크 월드 백업. 만들기 전에 묻고, RCON 이 있으면 저장을 멈춘 채로 압축."""
        from pathlib import Path as P_

        from jarvis.connect.secrets import SecretStore
        from jarvis.mind import mcbackup, mclog

        dest = P_(getattr(c, "mc_backup_dir", "") or P_(self.data_dir or ".") / "mc_backups")
        if op == "backup_list":
            return Outcome(True, mcbackup.backups_text(dest))
        server = mclog.server_dir(c)
        if server is None:
            return Outcome(False, "마크 서버 폴더를 몰라요. 설정 `[connect] mc_server_dir` 에 서버 폴더를 넣어 주세요.")
        dirs = mcbackup.world_dirs(server)
        if not dirs:
            return Outcome(False, f"{server} 에서 월드 폴더를 못 찾았어요 (server.properties 의 level-name).")
        size = mcbackup.folder_size(dirs)
        pw = SecretStore(self.data_dir).get("mc:rcon")
        how = ("RCON 으로 서버 저장을 잠깐 멈추고(save-off, save-all flush) 압축한 뒤 다시 켤게요(save-on). "
               if pw else "RCON 비밀번호가 없어서 저장을 멈추지 못해요. 서버가 켜져 있으면 저장 중이던 부분이 어긋날 수 있으니 서버를 끄고 하는 게 안전해요. ")
        q = (f"마크 월드({', '.join(d.name for d in dirs)}, {size / 2**30:.2f}GB)를 {dest} 에 zip 으로 백업할까요? "
             + how + "원본과 예전 백업은 그대로 둬요.")
        if not self.gate.allow("mc_world_backup", q):
            return Outcome(False, "알겠어요, 백업하지 않았어요.")

        def run() -> str:
            r = None
            try:
                if pw:
                    from jarvis.remote.rcon import Rcon

                    r = (self.rcon_factory or Rcon)(c.mc_host, c.mc_port, pw)
                out, n, sz, skipped = mcbackup.make_backup(server, dest, rcon=r)
                msg = f"마크 월드 백업을 만들었어요: {out.name} (파일 {n}개, 원래 {sz / 2**30:.2f}GB → {out.stat().st_size / 2**30:.2f}GB)."
                if skipped:
                    msg += f" 열려 있어서 못 넣은 파일 {len(skipped)}개: " + ", ".join(skipped[:3])
                return msg
            except mcbackup.SaveOnFailed as e:
                done = f"백업은 {e.result[0].name} 로 만들었지만, " if getattr(e, "result", None) else "백업을 못 만들었고, "
                return done + f"서버에 save-on 을 못 보냈어요 ({e}). 서버 콘솔에서 save-on 을 쳐 주세요. 안 하면 자동 저장이 꺼진 채예요."
            except (OSError, RuntimeError) as e:
                return f"마크 월드 백업을 못 했어요: {e}. 서버 자동 저장은 원래대로예요."
            finally:
                if r is not None:
                    try:
                        r.close()
                    except Exception:
                        pass

        lw = getattr(self.app, "livewatch", None)
        note = getattr(lw, "notify", None)
        if note is not None and size > 200 * 2**20:   # 큰 월드는 뒤에서 하고 끝나면 알림
            threading.Thread(target=lambda: note(run()), daemon=True, name="mc-backup").start()
            return Outcome(True, f"마크 월드 백업을 시작했어요 ({size / 2**30:.2f}GB). 끝나면 알려 드릴게요.")
        msg = run()
        return Outcome(msg.startswith("마크 월드 백업을 만들었어요"), msg)

    def _mc_log(self, op: str, c, day: int = 0) -> Outcome:
        """마크 서버 logs/latest.log 읽기. 보기만 하고 아무것도 안 바꿈."""
        from jarvis.mind import mclog

        path = mclog.log_path(c)
        if path is None:
            return Outcome(False, "마크 서버 폴더를 몰라요. 설정 `[connect] mc_server_dir` 에 서버 폴더(예: D:\\server)를 넣어 주세요.")
        lw = getattr(self.app, "livewatch", None)
        w = getattr(lw, "mclog", None)
        if op == "logwatch_off":
            mclog.save_on(self.data_dir, False)
            if w is not None:
                w.stop()
            return Outcome(True, "마크 서버 에러 알림을 껐어요.")
        if op == "log" and day:
            from datetime import date, timedelta

            when = date.today() - timedelta(days=day)
            files = mclog.day_logs(path.parent.parent, when)
            if not files:
                return Outcome(False, f"{when:%m}월 {when:%d}일 서버 로그가 없어요 ({path.parent} 에 {when:%Y-%m-%d}-N.log.gz 가 없음).")
            lines = []
            try:
                for fp in files:
                    lines += mclog.read_gz(fp)
            except OSError as e:
                return Outcome(False, f"서버 로그를 못 읽었어요: {e}")
            label = f"{when:%m}월 {when:%d}일, 파일 {len(files)}개"
            return Outcome(True, mclog.summarize(mclog.parse(lines), label=label), {"private": True})
        if not path.is_file():
            return Outcome(False, f"서버 로그 파일이 없어요: {path}")
        if op == "logwatch_on":
            mclog.save_on(self.data_dir, True)
            if w is not None:
                w.start(path)
                return Outcome(True, "이제부터 마크 서버에 새 에러가 생기면 알려 드릴게요 (지금까지 있던 에러는 빼고). 끄려면 \"마크 서버 에러 알림 그만\".")
            return Outcome(True, "마크 서버 에러 알림을 켜 두었어요. 자비스가 알아서 살피기를 할 때부터 알려 드려요.")
        try:
            entries = mclog.parse(mclog.read_tail(path))
        except OSError as e:
            return Outcome(False, f"서버 로그를 못 읽었어요: {e}")
        # 로그에는 플레이어 이름·채팅이 섞일 수 있어서 기억·학습 자료에 남기지 않음
        return Outcome(True, mclog.summarize(entries), {"private": True})

    mc_ping_connect = None   # 시험용

    def _mc_ping(self, host: str, port: int) -> Outcome:
        """RCON 없이 서버 목록 핑으로 켜져 있는지·접속자 수 (minecraft.wiki Server List Ping)."""
        from jarvis.remote.mcping import status

        try:
            st = status(host, int(port), connect=self.mc_ping_connect)
        except (OSError, ValueError) as e:
            return Outcome(False, f"마크 서버({host}:{port})에 연결이 안 돼요. 꺼져 있거나 주소·포트가 다를 수 있어요 ({e}).")
        names = f" ({', '.join(st['names'][:10])})" if st["names"] else ""
        motd = f"\n서버 소개: {st['motd'][:80]}" if st["motd"] else ""
        return Outcome(True, f"마크 서버({host}:{port}) 켜져 있어요. 접속 {st['online']}/{st['max']}명{names}, 버전 {st['version']}, 응답 {st['ms']}ms."
                       + motd)

    # --- 게임 모드 ------------------------------------------------------------
    def _do_game(self, a, u, text) -> Outcome:
        from jarvis.mind.understand import game_args

        if not a.get("op"):
            a = game_args(text)
        lw = getattr(self.app, "livewatch", None)
        if lw is None:
            return Outcome(False, "게임 모드는 자비스를 켜 두었을 때(채팅 창·알림 영역) 써요.")
        g, op = lw.game, a["op"]
        if op in ("is_game", "not_game"):
            p = g.mark(op == "is_game")
            if not p:
                return Outcome(False, "지금 앞에 있는 프로그램을 못 읽었어요.")
            g.manual = None
            msg = g.tick(self.app.cfg.proactive.game_mode_auto) or ""
            what = "게임으로" if op == "is_game" else "게임이 아닌 걸로"
            return Outcome(True, f"{p} 를 {what} 기억할게요. {msg}".strip())
        if op == "status":
            return Outcome(True, g.status())
        g.manual = {"on": True, "off": False, "auto": None}[op]
        msg = g.tick(self.app.cfg.proactive.game_mode_auto)
        if g.on:
            self.app.registry.enforce()
        if op == "auto":
            return Outcome(True, "게임 모드를 다시 알아서 정할게요. " + (msg or g.status()))
        return Outcome(True, msg or g.status())

    # --- 화면 구석 표시 ------------------------------------------------------
    def _do_overlay(self, a, u, text) -> Outcome:
        """'구석 표시 꺼줘/켜줘': 화면 구석 자비스 표시 (채팅 창으로 켰을 때 있음)."""
        from jarvis.mind.understand import overlay_args

        if not a.get("op"):
            a = overlay_args(text)
        ov = getattr(self.app, "overlay", None)
        if ov is None:
            return Outcome(False, "구석 표시는 채팅 창(자비스.bat)으로 켰을 때 쓸 수 있어요.")
        on = a["op"] == "on"
        if on and not ov.start():
            return Outcome(False, f"구석 표시를 못 켰어요: {ov.last_error}")
        ov.show(on)
        return Outcome(True, "화면 구석 표시를 켰어요." if on else "화면 구석 표시를 숨겼어요. '구석 표시 켜줘'로 다시 켤 수 있어요.")

    # --- 화면 저장 ------------------------------------------------------------
    def _do_snapshot(self, a, u, text) -> Outcome:
        """'지금 화면 저장해줘': 화면 사진을 snapshots 폴더에 남기고, 그때 창 이름·메모와 함께 기억. 지우지 않음."""
        import os
        from datetime import datetime as dt_
        from pathlib import Path as P_

        from jarvis.mind.understand import snapshot_args
        from jarvis.parts.screen import OllamaVision, ScreenWatcher

        if not a.get("op"):
            a = snapshot_args(text)
        op = a["op"]
        folder = P_(self.data_dir or ".") / "snapshots"
        if op == "save":
            fg = {}
            try:
                from jarvis.core.foreground import foreground

                fg = (self.foreground_reader or foreground)() or {}
            except Exception:
                pass
            title = fg.get("title", "")
            excl = getattr(getattr(getattr(self.app, "cfg", None), "parts", None), "watch_exclude", []) or []
            if any(w.lower() in title.lower() for w in excl):
                if not self.gate.allow("snapshot_private", f"'{title}' 창은 비밀번호·결제 같은 창일 수 있어요. 그래도 화면을 저장할까요?"):
                    return Outcome(False, "알겠어요, 저장하지 않았어요.")
            watcher = self.screen_grabber or self.reg.find(ScreenWatcher)
            if watcher is None or (hasattr(watcher, "available") and not watcher.available()):
                return Outcome(False, "화면을 잡을 수 없어요 (mss 설치 필요).")
            png = watcher.call(force=True) if hasattr(watcher, "call") else watcher()
            folder.mkdir(parents=True, exist_ok=True)
            name = dt_.now().strftime("%Y%m%d-%H%M%S") + ".png"
            (folder / name).write_bytes(png)
            note = str(a.get("note", "")).strip()
            self.memory.add("snapshot", f"{fg.get('process', '')}: {title}" + (f" — {note}" if note else ""),
                            meta={"file": str(folder / name), "title": title, "process": fg.get("process", ""), "note": note})
            return Outcome(True, f"화면을 저장했어요: {folder / name}" + (f" (메모: {note})" if note else ""))
        if op == "find":
            words = [w for w in str(a.get("query", "")).lower().split() if w]
            since = time.time() - a["days"] * 86400 if a.get("days") else 0
            rows = [e for e in self.memory.recent(2000, kind="snapshot")
                    if e.t >= since and all(w in (e.context + " " + (e.meta or {}).get("desc", "")).lower() for w in words)]
            rows = [e for e in rows if os.path.exists((e.meta or {}).get("file", ""))][:10]
            self.last_snapshots = rows
            if not rows:
                return Outcome(False, f"저장한 화면을 못 찾았어요. '화면 캡처'라고 하시면 {folder}에 저장해요. 윈도우 캡처(Win+Shift+S)는 클립보드에만 담겨요.")
            lines = [f"저장한 화면 {len(rows)}개 (최근 것부터):"]
            for i, e in enumerate(rows, 1):
                lines.append(f"{i}. {dt_.fromtimestamp(e.t):%m-%d %H:%M} {e.context[:80]}")
            lines.append(f"저장하는 곳: {folder}")
            lines.append("'1번 화면 설명해줘'라고 하시면 그 화면을 보고 설명해요.")
            return Outcome(True, "\n".join(lines))
        if op == "describe":
            rows = getattr(self, "last_snapshots", []) or [e for e in self.memory.recent(50, kind="snapshot")][:10]
            n = int(a.get("number", 0) or 0)
            if not (1 <= n <= len(rows)):
                return Outcome(False, "몇 번 화면인지 모르겠어요. 먼저 '저장한 화면 찾아줘'라고 해 주세요.")
            e = rows[n - 1]
            path = (e.meta or {}).get("file", "")
            vision = self.reg.find(OllamaVision)
            if vision is None or not vision.available():
                return Outcome(False, f"화면을 보려면 화면 이해 모델(qwen3-vl:2b)이 필요해요. 파일: {path}")
            q = str(a.get("task") or text)
            ans = str(self.reg.use(vision).call(png=P_(path).read_bytes(), question=f"사용자의 말: \"{q}\". 이 화면을 보고 한국어로 답해라."))
            if ans and not (e.meta or {}).get("desc"):
                e.meta["desc"] = ans[:300]
                self.memory.db.execute("UPDATE episodes SET meta=? WHERE id=?", (json.dumps(e.meta, ensure_ascii=False), e.id))
                self.memory.db.commit()
            return Outcome(True, f"{ans}\n(파일: {path})")
        return Outcome(False, "화면으로 무엇을 할지 모르겠어요.")

    # --- 타이머·알람 --------------------------------------------------------
    def _do_timer(self, a, u, text) -> Outcome:
        from datetime import datetime as dt_

        from jarvis.mind.alarms import left_text
        from jarvis.mind.understand import timer_args
        from jarvis.mind.when import parse_when

        if not a.get("op"):
            a = timer_args(text)
        op, now = a["op"], time.time()
        if op == "hint":   # '1분 타이머랑 2분 타이머': 맞추지 않고 말만
            return Outcome(False, a["say"])
        if op == "day_cancel_hint":
            return Outcome(False, "반복 알람에서 어떤 요일만 빼고 끄기는 아직 못 해요. '반복 알림 보여줘'로 번호를 보고 그 알람을 끈 뒤, "
                                  "'평일 7시에 깨워줘'처럼 다시 맞춰 주세요. 아무것도 끄지 않았어요.")
        if op == "device_timer_hint":
            dv_ = str(a.get("device") or "기기")
            ob_ = "을" if dv_ and "가" <= dv_[-1] <= "힣" and (ord(dv_[-1]) - 0xAC00) % 28 else "를"
            return Outcome(False, f"{dv_}{ob_} 몇 분 뒤에 끌까요? 예: '{dv_} 1시간 뒤에 꺼'. 아무것도 맞추지 않았어요.")
        if op == "stopwatch":   # 자비스를 끄면 사라짐 (울리지 않고 지난 시간만 셈)
            sw = getattr(self, "_stopwatch", None)

            def _fmt(sec: float) -> str:
                sec = int(sec)
                h, m_, s_ = sec // 3600, sec % 3600 // 60, sec % 60
                return (f"{h}시간 " if h else "") + (f"{m_}분 " if h or m_ else "") + f"{s_}초"
            if a.get("do") == "start":
                again = sw is not None
                self._stopwatch = time.monotonic()
                return Outcome(True, "스톱워치를 처음부터 다시 셀게요." if again else "스톱워치 시작했어요. '스톱워치 멈춰'라고 하시면 걸린 시간을 알려 드려요.")
            if sw is None:
                return Outcome(False, "켜 둔 스톱워치가 없어요. '스톱워치 시작'이라고 해 주세요.")
            if a.get("do") == "stop":
                self._stopwatch = None
                return Outcome(True, f"스톱워치를 멈췄어요: {_fmt(time.monotonic() - sw)}")
            return Outcome(True, f"스톱워치 {_fmt(time.monotonic() - sw)} 지났어요 (계속 세는 중).")
        if op == "add":
            secs = int(a.get("seconds", 0) or 0)
            if secs <= 0:
                return Outcome(False, "몇 분 타이머인지 말씀해 주세요. 예: '5분 타이머'")
            label = a.get("label") or ""
            rid_ = self.memory.add_reminder(now + secs, (f"{label} " if label else "") + f"{left_text(secs)} 타이머가 끝났어요.")
            self._last_timer = (rid_, now, f"{left_text(secs)} 타이머" + (f" ({label})" if label else ""))   # '방금 거 취소'로 끌 수 있게
            return Outcome(True, f"{left_text(secs)} 타이머를 맞췄어요" + (f" ({label})" if label else "") + f". {dt_.fromtimestamp(now + secs):%H:%M:%S}에 울려요.")
        if op == "extend":   # '타이머 10분 더': 가장 먼저 울릴 타이머를 늘림 (그 타이머는 '끔'으로 남기고 새로 맞춤)
            tl = [r for r in self.memory.pending_reminders() if "타이머" in r[2]]
            if not tl:
                return Outcome(False, "늘릴 타이머가 없어요. '10분 타이머'처럼 새로 맞춰 주세요.")
            if len(tl) > 1:
                return Outcome(False, f"타이머가 {len(tl)}개예요. '남은 시간'으로 보고 '1번 타이머 꺼줘' 하신 뒤 새로 맞춰 주세요.")
            rid, due, label = tl[0]
            secs = int(a.get("seconds", 0))
            self.memory.cancel_reminder(rid)
            self.memory.add_reminder(due + secs, label)
            return Outcome(True, f"타이머를 {left_text(secs)} 늘렸어요. {dt_.fromtimestamp(due + secs):%H:%M:%S}에 울려요 ({left_text(due + secs - now)} 남음).")
        if op == "sound":
            return Outcome(False, "알람 소리는 아직 바꿀 수 없어요. 지금은 윈도우 삐 소리로만 울려요 (채팅 창 알림도 같이 떠요).")
        if op == "pause_refuse":
            return Outcome(False, "타이머 잠깐 멈추기는 아직 못 해요. '타이머 10분 더'로 늘리거나 '타이머 꺼'로 끌 수 있어요.")
        if op == "shift":   # '알람 30분 늦춰': 맞춰 둔 알람(타이머 말고)이 하나일 때만 그만큼 옮김
            al = [r for r in self.memory.pending_reminders() if "타이머" not in r[2]]
            if len(al) != 1:
                return Outcome(False, ("옮길 알람이 없어요." if not al else f"알람이 {len(al)}개예요. '7시 알람 7시 반으로 바꿔줘'처럼 어느 알람인지 말해 주세요."))
            rid, due, label = al[0]
            new = due + int(a.get("minutes") or 0) * 60
            if new <= now:
                return Outcome(False, f"{dt_.fromtimestamp(new):%m-%d %H:%M}은 이미 지난 시각이라 옮기지 않았어요.")
            self.memory.cancel_reminder(rid)
            self.memory.add_reminder(new, label)
            return Outcome(True, f"알람을 {dt_.fromtimestamp(due):%H:%M}에서 {dt_.fromtimestamp(new):%H:%M}로 옮겼어요 ({left_text(new - now)} 뒤).")
        if op == "move" and not str(a.get("src") or "").strip():   # '알람 7시 반으로 바꿔': 맞춰 둔 알람(타이머 말고)이 하나일 때만
            al = [r for r in self.memory.pending_reminders() if "타이머" not in r[2]]
            if len(al) != 1:
                return Outcome(False, ("바꿀 알람이 없어요." if not al else f"알람이 {len(al)}개예요. '알람 7시를 7시 반으로 바꿔줘'처럼 어느 알람인지 말해 주세요."))
            a = dict(a, src=f"{dt_.fromtimestamp(al[0][1]):%H}시 {dt_.fromtimestamp(al[0][1]):%M}분")
        if op == "move":   # 맞춰 둔 알람 하나를 다른 시각으로 (예전 것은 '끔'으로 남김)
            sw, tw = parse_when(str(a.get("src", "")), dt_.now()), parse_when(str(a.get("dst", "")), dt_.now())
            if sw is None or sw.start is None or tw is None or tw.start is None:
                return Outcome(False, "어느 알람을 몇 시로 바꿀지 모르겠어요. 예: '알람 7시를 7시 반으로 바꿔줘'")
            rows = [r for r in self.memory.pending_reminders()
                    if (dt_.fromtimestamp(r[1]).hour, dt_.fromtimestamp(r[1]).minute) == (sw.start.hour, sw.start.minute)]
            if not rows:
                return Outcome(False, f"{sw.start:%H:%M}에 맞춘 알람이 없어요. '알람 뭐 있어'로 확인해 주세요.")
            if len(rows) > 1:
                return Outcome(False, f"{sw.start:%H:%M} 알람이 {len(rows)}개예요. '알람 뭐 있어'로 보고 번호로 꺼 주세요.")
            rid, due, label = rows[0]
            old = dt_.fromtimestamp(due)
            said_day = re.search(r"(오늘|내일|낼|모레|글피|[월화수목금토일]요일|\d{1,2}\s*월|\d{1,2}\s*일(?!\s*간))", str(a.get("dst", "")))
            new = tw.start if (tw.day is not None and said_day) else old.replace(hour=tw.start.hour, minute=tw.start.minute)   # '7시를 7시 반으로': 그 알람의 날은 그대로 (전에는 자정 넘어 말하면 오늘 7시 반으로 옮겼음)
            if new.timestamp() <= now:
                return Outcome(False, f"{new:%m-%d %H:%M}은 이미 지난 시각이에요.")
            self.memory.cancel_reminder(rid)
            self.memory.add_reminder(new.timestamp(), label)
            from jarvis.mind.when import ko_day

            return Outcome(True, f"알람을 {old:%H:%M}에서 {ko_day(new)} {new:%H:%M}로 바꿨어요 ({left_text(new.timestamp() - now)} 뒤).")
        if op == "add_at":
            w = parse_when(a.get("text") or text, dt_.now())
            if w is None or w.start is None:
                if re.fullmatch(r"\s*타이머\s*(좀|하나)?\s*[?!.]?\s*", text):   # '타이머'만: 몇 분인지 물음
                    return Outcome(False, "몇 분 타이머를 맞출까요? 예: '5분 타이머'. 맞춰 둔 것은 '타이머 목록'으로 볼 수 있어요.")
                if "타이머" in text and not re.search(r"(알람|깨워)", text):   # '라면 타이머': 몇 분인지 물음 (전에는 몇 시냐고 물었음)
                    lb_ = str(a.get("label") or "").strip()
                    return Outcome(False, f"몇 분 타이머를 맞출까요? 예: '{lb_ or '라면'} 타이머 3분'. 아무것도 맞추지 않았어요.")
                return Outcome(False, "몇 시에 울릴지 모르겠어요. 예: '내일 오전 7시 알람'")
            due = w.start.timestamp()
            if due <= now:
                return Outcome(False, f"{w.start:%m-%d %H:%M}은 이미 지난 시각이에요.")
            label = a.get("label") or ("일어날 시간이에요." if "깨워" in text or "모닝콜" in text else "알람이에요.")
            self.memory.add_reminder(due, label)
            from jarvis.mind.when import ko_day

            hm_ = re.search(r"(\d{1,2})\s*시", text)
            pm_ = (f" 오후 {int(hm_.group(1))}시로 했어요. 새벽이면 '새벽 {int(hm_.group(1))}시'라고 말해 주세요."
                   if hm_ and 1 <= int(hm_.group(1)) <= 6 and w.start.hour == int(hm_.group(1)) + 12 and not re.search(r"(오전|오후|새벽|아침|저녁|밤|낮)", text) else "")
            return Outcome(True, f"{ko_day(w.start)} {w.start:%H:%M}에 알람을 맞췄어요 ({left_text(due - now)} 뒤).{pm_}")
        rows = self.memory.pending_reminders()
        if op == "list":
            from jarvis.mind.schedule import describe

            self.last_timer_ids = ([r[0] for r in rows], time.time())   # '2번 꺼'가 이 목록 번호를 따르게 (하나 끈 뒤에도 번호가 안 밀림)
            sch = self.memory.schedules()   # '30분마다', '매일 9시', '30분 뒤에 거실 불' 같은 예약도 같이
            if not rows and not sch:
                return Outcome(True, "맞춰 둔 타이머·알람·예약이 없어요.")
            lines = [f"타이머·알람 {len(rows)}개"] if rows else ["타이머·알람 없음"]
            for i, (_, due, txt) in enumerate(rows, 1):
                lines.append(f"{i}. {dt_.fromtimestamp(due):%m-%d %H:%M:%S} ({left_text(due - now)} 남음) {_timer_label(txt)}")   # '라면 3분 타이머' (전에는 '…타이머가 끝났어요.')
            if sch:
                lines.append(f"예약 {len(sch)}개 (끄려면 /예약취소 번호)")
                lines += [f"- 예약 {sid}번: {describe(every)} '{text}'" + (" (알림)" if kind == "remind" else "") for sid, kind, text, every, _ in sch]
            return Outcome(True, "\n".join(lines))
        if op == "left":
            label = str(a.get("label", ""))
            hit = [r for r in rows if label and label in r[2]]
            if not hit and re.fullmatch(r"(세탁기|건조기|식기\s*세척기|로봇\s*청소기|청소기|밥솥|전기\s*밥솥|에어\s*프라이어|오븐)", label.strip()) \
                    and self._part(Kind.HOME) is not None:   # '세탁기 몇 분 남았어': 맞춘 타이머가 없으면 그 기기 상태를 봄 (보기만)
                return self._do_home({"op": "state", "device": label.strip()}, u, text)
            if not hit:
                return Outcome(False, f"'{label}' 타이머가 없어요 (이미 울렸거나 안 맞췄어요).")
            rid, due, txt = min(hit, key=lambda r: r[1])
            return Outcome(True, f"'{label}'은(는) 아직이에요. {left_text(due - now)} 남았어요 ({dt_.fromtimestamp(due):%H:%M:%S}에 울려요).")
        if op == "cancel" and a.get("label"):   # '라면 타이머 꺼', '물 알림 그만': 그 이름이 든 것만 (전에는 다른 타이머를 껐음)
            lab = str(a["label"])
            hit = [r for r in rows if lab in r[2]]
            tm_ = re.fullmatch(r"(오전|오후|아침|저녁|밤|새벽|낮)?\s*(\d{1,2})\s*시(?:\s*(\d{1,2})\s*분|\s*(반))?\s*(에|에\s*맞춘|짜리)?", lab.strip())
            if not hit and tm_:   # '7시 알람 꺼': 이름이 아니라 울릴 시각으로 찾음 (전에는 '7시'라는 이름을 찾아 못 껐음)
                h_, mi_ = int(tm_.group(2)) % 24, (30 if tm_.group(4) else int(tm_.group(3) or 0))
                hs_ = {h_ + 12} if tm_.group(1) in ("오후", "저녁", "밤") and h_ < 12 else {h_} if tm_.group(1) else {h_ % 12, h_ % 12 + 12}
                hit = [r for r in rows if dt_.fromtimestamp(r[1]).hour in hs_ and dt_.fromtimestamp(r[1]).minute == mi_]
                if len({dt_.fromtimestamp(r[1]).hour for r in hit}) > 1:
                    return Outcome(False, f"그 시각 알람이 오전·오후에 다 있어요. '오전 {h_ % 12}시 알람 꺼'처럼 말해 주세요. 아무것도 끄지 않았어요.")
                if not hit:
                    sch_ = [r for r in self.memory.schedules() if any(str(r[3]).endswith(f":{hh:02d}:{mi_:02d}") for hh in hs_)]
                    if len(sch_) == 1:
                        from jarvis.mind.schedule import describe

                        self.memory.stop_schedule(sch_[0][0])
                        return Outcome(True, f"{sch_[0][0]}번 반복 예약을 껐어요: {describe(sch_[0][3])} '{sch_[0][2]}'")
                    if len(sch_) > 1:
                        return Outcome(False, f"그 시각 반복 예약이 {len(sch_)}개예요. '예약 뭐 있어'로 보고 '1번 예약 취소'처럼 말해 주세요.")
            if hit:
                for rid, _, _ in hit:
                    self.memory.cancel_reminder(rid)
                return Outcome(True, f"{len(hit)}개를 껐어요: " + ", ".join(_timer_label(t_) for _, _, t_ in hit))
            sch = [r for r in self.memory.schedules() if lab in r[2]]
            if not sch:   # '물 마시기 알림 그만' ↔ '물 마시라고': 끝말(기·라고·하라고)을 빼고 견줌 (전에는 못 찾았음)
                def _stem(s_: str) -> str:
                    s_ = re.sub(r"\s+", "", str(s_))
                    return re.sub(r"(하기|기|하라고|으라고|라고|하자|해)$", "", s_)
                st_ = _stem(lab)
                sch = [r for r in self.memory.schedules() if len(st_) >= 2 and st_ in _stem(r[2])]
            if len(sch) == 1:   # 반복 알림이면 그 예약을 끔 (지우지 않음)
                from jarvis.mind.schedule import describe

                self.memory.stop_schedule(sch[0][0])
                return Outcome(True, f"{sch[0][0]}번 반복 예약을 껐어요: {describe(sch[0][3])} '{sch[0][2]}'")
            if len(sch) > 1:
                return Outcome(False, f"'{lab}'이(가) 든 반복 예약이 {len(sch)}개예요. '예약 뭐 있어'로 보고 '1번 예약 취소'처럼 말해 주세요.")
            if re.fullmatch(r"(카톡|카카오톡|유튜브|크롬|엣지|인스타|인스타그램|네이버|치지직|스팀|텔레그램|라인|슬랙|팀즈|줌|메일|아웃룩|지메일|윈도우|앱|프로그램)", lab.replace(" ", "")):
                return Outcome(False, f"'{lab}' 이름의 타이머·알람·알림은 없어요. {lab} 앱이 띄우는 알림을 끄려면 윈도우 설정의 '시스템 > 알림'에서 그 앱을 끄면 돼요. "   # '카톡 알림 꺼': 앱 알림이었음 (전에는 없다고만 했음)
                                      "'알림 설정 열어'라고 하시면 그 화면을 열지 물어봐요. 아무것도 끄지 않았어요.")
            return Outcome(False, f"'{lab}' 타이머·알람·알림이 없어요 (이미 울렸거나 안 맞췄어요).")
        if op == "cancel" and a.get("day"):   # '내일 알람 꺼': 그날 울릴 것만
            from datetime import timedelta as td_

            want = (dt_.now() + td_(days=1 if a["day"] == "tomorrow" else 0)).date()
            day_rows = [r for r in rows if dt_.fromtimestamp(r[1]).date() == want]
            if not day_rows and a["day"] == "tomorrow" and dt_.now().hour < 5:   # 새벽 1시에 '내일 알람 꺼': 자기 전에 말하는 '내일 아침'은 오늘 아침 (그렇다고 말함)
                morning = [r for r in rows if dt_.fromtimestamp(r[1]).date() == dt_.now().date() and dt_.fromtimestamp(r[1]).hour < 12]
                if morning:
                    for rid, _, _ in morning:
                        self.memory.cancel_reminder(rid)
                    return Outcome(True, f"자정이 지나서 오늘 아침 것으로 봤어요. {len(morning)}개를 껐어요: "
                                         + ", ".join(f"{dt_.fromtimestamp(d_):%H:%M} {_timer_label(t_)}" for _, d_, t_ in morning))
            rows = day_rows
        if op == "cancel":
            if not rows:
                return Outcome(False, "끌 타이머·알람이 없어요.")
            n = int(a.get("number", 0) or 0)
            kind_word = "" if re.search(r"(알림|전부|모든\s*거)", text) else ("타이머" if "타이머" in text else ("알람" if re.search(r"(알람|모닝콜)", text) else ""))
            if kind_word and not n:   # '타이머 다 꺼'는 타이머만 ('2번 타이머 꺼'의 번호는 보여 준 목록 번호라 거르지 않음), '알람 다 꺼'는 타이머가 아닌 것만 (전에는 알림까지 다 껐음)
                rows = [r for r in rows if ("타이머" in r[2]) == (kind_word == "타이머")] or ([] if a.get("all") else rows)
                if not rows:
                    return Outcome(False, f"끌 {kind_word}가 없어요.")
            if re.search(r"(방금|마지막|아까|^그)\s*(맞춘|넣은|한|만든)?\s*(거|것|알림|알람|타이머)", text.strip()) and not n:
                rows = [max(rows, key=lambda r: r[0])]   # '방금 알림 취소': 가장 최근에 맞춘 것
            if a.get("all"):
                pick = rows
                if len(rows) > 1 and not self.gate.allow("reminder_cancel_all", f"타이머·알람·알림 {len(rows)}개를 모두 끌까요? ({', '.join(t for _, _, t in rows[:3])}{' 등' if len(rows) > 3 else ''})"):
                    return Outcome(False, "알겠어요, 하나도 끄지 않았어요.")
            elif n:
                ids, t_ids = getattr(self, "last_timer_ids", ([], 0.0))
                if ids and time.time() - t_ids < 600 and 1 <= n <= len(ids):   # 보여 드린 목록의 번호
                    pick = [r for r in rows if r[0] == ids[n - 1]]
                    if not pick:
                        return Outcome(False, f"{n}번은 이미 껐거나 울렸어요.")
                else:
                    if not (1 <= n <= len(rows)):
                        return Outcome(False, f"{n}번은 없어요. '남은 시간'이라고 하시면 목록을 보여 드려요.")
                    pick = [rows[n - 1]]
            elif len(rows) == 1:
                pick = rows
            else:
                return Outcome(False, f"타이머·알람이 {len(rows)}개 있어요. '1번 타이머 꺼줘' 또는 '알람 다 꺼줘'라고 해 주세요.")
            for rid, _, _ in pick:
                self.memory.cancel_reminder(rid)
            return Outcome(True, f"{len(pick)}개를 껐어요: " + ", ".join(_timer_label(t) for _, _, t in pick))
        return Outcome(False, "타이머로 무엇을 할지 모르겠어요.")

    # --- 할 일 목록 ---------------------------------------------------------
    def _todo_text(self, rows, title: str) -> str:
        from datetime import datetime as dt_

        from jarvis.mind.when import ko_day

        self.last_todos = rows
        self.last_todos_time = time.time()
        if not rows:
            return f"{title}이 없어요."
        lines = [f"{title} {len(rows)}개"]
        for i, (tid, txt, due, t0) in enumerate(rows, 1):
            lines.append(f"{i}. {txt}" + (f" (기한 {ko_day(dt_.fromtimestamp(due))})" if due else ""))
        return "\n".join(lines)

    def _do_todo(self, a, u, text) -> Outcome:
        from datetime import datetime as dt_

        from jarvis.mind.understand import todo_args
        from jarvis.mind.when import day_range, parse_when

        if not a.get("op"):
            a = todo_args(text)
        op = a["op"]
        if op == "add":
            what = re.sub(r"^\d{1,2}\s*개\s*(추가|넣어)?\S*\s*", "", str(a.get("text", "")).strip())
            if not what:
                return Outcome(False, "무엇을 할 일에 넣을지 말씀해 주세요. 예: '할 일 추가해줘: 장보기'")
            many = [p.strip(" .") for p in re.split(r"\s*,\s*|(?<=\S)(?:이랑|랑|하고)\s+", what) if p.strip(" .")]
            if len(many) > 1 and all(len(p) <= 20 for p in many) and not re.search(r"(까지|전에|내일|모레|요일)", what):
                for p in many:   # '할 일 추가 빨래, 청소', '빨래랑 청소 할 일에 넣어'
                    self.memory.add_todo(p, None)
                self.last_todos = self.memory.todos()
                return Outcome(True, f"할 일 {len(many)}개를 넣었어요: " + ", ".join(many))
            due = None
            w = parse_when(what, dt_.now())
            if w is not None and w.day is not None and re.search(r"(까지|전에|오늘|내일|모레|요일|\d+\s*일)", what):
                due = (w.range_end if w.range_end else day_range(w)[1]).timestamp() - 1
            if due:   # '다음 주 수요일까지 보고서' -> 이름은 '보고서' (기한은 따로 보여 줌)
                name = re.sub(r"\s*((오늘|내일|모레|이번\s*주|다음\s*주|담주)?\s*([월화수목금토일]요일|오늘|내일|모레|\d{1,2}\s*월\s*\d{1,2}\s*일|\d{1,2}\s*일))\s*(까지|전에)(는|에)?\s*", " ", what).strip()   # 앞이든 뒤든 ('우유 사기 내일까지')
                what = name or what
            same = [r for r in self.memory.todos() if str(r[1]).replace(" ", "") == what.replace(" ", "")]
            if same:   # '우유 사기'를 두 번 넣으면 두 줄이 되던 것
                return Outcome(True, f"'{same[0][1]}'는 이미 할 일에 있어요.")
            self.memory.add_todo(what, due)
            return Outcome(True, f"할 일에 넣었어요: {what}" + (f" (기한 {dt_.fromtimestamp(due):%m-%d})" if due else ""))
        if op == "drop_all":   # 지우지 않고 '뺀 일'로 (되돌릴 수 있게)
            rows = self.memory.todos()
            if a.get("word"):
                rows = [r for r in rows if str(r[1]).startswith(str(a["word"]))]
                if not rows:
                    return Outcome(False, f"'{a['word']}' 목록이 비어 있어요.")
            if not rows:
                return Outcome(False, "남은 할 일이 없어요.")
            if not self.gate.allow("todo_drop_all", f"남은 할 일 {len(rows)}개를 모두 뺄까요? " + ", ".join(str(r[1]) for r in rows[:8])):
                return Outcome(False, "알겠어요, 그대로 둘게요.")
            for r in rows:
                self.memory.set_todo(int(r[0]), 2)
            self.last_todos = []
            return Outcome(True, f"할 일 {len(rows)}개를 뺐어요 (기록은 남아 있어요): " + ", ".join(str(r[1]) for r in rows[:8]))
        if op == "done_all":
            rows = self.memory.todos()
            if a.get("word"):
                rows = [r for r in rows if str(r[1]).startswith(str(a["word"]))]
                if not rows:
                    return Outcome(False, f"'{a['word']}' 목록이 비어 있어요.")
            if not rows:
                return Outcome(False, "남은 할 일이 없어요.")
            if not self.gate.allow("todo_done_all", f"남은 할 일 {len(rows)}개를 모두 끝낸 걸로 할까요? " + ", ".join(str(r[1]) for r in rows[:8])):
                return Outcome(False, "알겠어요, 그대로 둘게요.")
            for r in rows:
                self.memory.set_todo(int(r[0]), 1)
            self.last_todos = []
            return Outcome(True, f"수고하셨어요. {len(rows)}개를 끝낸 걸로 표시했어요.")
        if op in ("overdue", "urgent"):
            now = time.time()
            rows = self.memory.todos()
            if op == "overdue":
                rows = [r for r in rows if r[2] and r[2] < now]
                return Outcome(True, self._todo_text(rows, "기한이 지난 할 일"))
            rows = [r for r in rows if r[2]][:5]   # 기한 가까운 것부터 (todos 는 기한 순)
            return Outcome(True, self._todo_text(rows, "기한이 가까운 할 일") if rows else "기한을 정한 할 일이 없어요.")
        if op == "set_due":
            w = parse_when(str(a.get("when", "")), dt_.now())
            if w is None or w.day is None:
                return Outcome(False, "언제까지로 할지 모르겠어요. 예: '2번 할 일 금요일까지로 바꿔줘'")
            rows = getattr(self, "last_todos", None) or self.memory.todos()
            if a.get("number"):
                n = int(a["number"])
                pick = [rows[n - 1]] if 1 <= n <= len(rows) else []
            else:
                key = str(a.get("name", "")).replace(" ", "")
                pick = [r for r in self.memory.todos() if key and key in str(r[1]).replace(" ", "")]
            if len(pick) != 1:
                return Outcome(False, "어느 할 일인지 모르겠어요. '할 일 보여줘'로 번호를 보고 말해 주세요." if not pick
                               else "여러 개가 맞아요: " + ", ".join(str(r[1]) for r in pick[:5]))
            due = day_range(w)[1].timestamp() - 1
            self.memory.set_todo_due(int(pick[0][0]), due)
            from jarvis.mind.when import ko_day

            return Outcome(True, f"'{pick[0][1]}' 기한을 {ko_day(dt_.fromtimestamp(due))}까지로 바꿨어요.")
        if op == "done_id":
            if not self.memory.set_todo(int(a["id"]), 1):
                return Outcome(False, f"'{a.get('text')}'는 이미 끝냈거나 뺀 일이에요.")
            self.last_todos = self.memory.todos()
            return Outcome(True, f"수고하셨어요. '{a.get('text')}' 끝낸 걸로 표시했어요.")
        if op == "drop_name":   # 이름으로 빼기: 맞는 것이 하나일 때만, 지우지 않고 '뺀 일'로
            key = str(a.get("name", "")).replace(" ", "")
            w = str(a.get("word", ""))
            pick = [r for r in self.memory.todos() if key and key in str(r[1]).replace(" ", "") and (not w or w in str(r[1]))]
            if len(pick) != 1:
                self.last_todos = self.memory.todos()
                return Outcome(False, (f"'{a.get('name')}' 할 일이 없어요." if not pick else
                                       "여러 개가 맞아요. 번호로 말해 주세요 (예: '2번 할 일 빼줘'): " + ", ".join(str(r[1]) for r in pick[:5])))
            if not self.memory.set_todo(int(pick[0][0]), 2):
                return Outcome(False, f"'{pick[0][1]}'는 이미 끝냈거나 뺀 일이에요.")
            self.last_todos = self.memory.todos()
            return Outcome(True, f"'{pick[0][1]}'를 할 일에서 뺐어요 (기록은 남겨 둬요).")
        if op in ("done", "drop"):
            rows = getattr(self, "last_todos", None) or self.memory.todos()
            n = int(a.get("number", 0) or 0)
            if not (1 <= n <= len(rows)):
                return Outcome(False, f"{n}번 할 일이 없어요. 할 일은 {len(rows)}개예요 ('할 일 보여줘'로 번호 확인)." if rows else "남은 할 일이 없어요.")
            tid, txt = rows[n - 1][0], rows[n - 1][1]
            if not self.memory.set_todo(tid, 1 if op == "done" else 2):
                return Outcome(False, f"'{txt}'는 이미 끝냈거나 뺀 일이에요.")
            self.last_todos = self.memory.todos()
            return Outcome(True, (f"수고하셨어요. '{txt}' 끝낸 걸로 표시했어요." if op == "done" else f"'{txt}'를 할 일에서 뺐어요 (기록은 남겨 둬요)."))
        if a.get("all"):
            return Outcome(True, self._todo_text(self.memory.todos(1)[-20:], "끝낸 일"))
        if a.get("dropped"):   # '지운 할 일 보여줘': 뺀 일 (지우지 않고 남겨 둔 것)
            return Outcome(True, self._todo_text(self.memory.todos(2)[-20:], "뺀 할 일"))
        if a.get("day") in ("오늘", "내일", "모레"):   # '내일 할 일': 기한이 그날인 것만, 기한 없는 일은 개수만 알려 줌
            base = dt_.now().replace(hour=0, minute=0, second=0, microsecond=0) + __import__("datetime").timedelta(days={"오늘": 0, "내일": 1, "모레": 2}[a["day"]])
            lo_, hi_ = base.timestamp(), base.timestamp() + 86400
            rows = self.memory.todos()
            pick = [r for r in rows if r[2] and lo_ <= r[2] < hi_]
            free = len([r for r in rows if not r[2]])
            return Outcome(True, self._todo_text(pick, f"{a['day']}까지인 할 일") + (f"\n(기한 없는 할 일 {free}개는 '할 일 보여줘'로 볼 수 있어요)" if free else ""))
        if a.get("word"):   # '장보기 목록': 그 말이 든 할 일만
            w = str(a["word"])
            return Outcome(True, self._todo_text([r for r in self.memory.todos() if w in str(r[1])], f"'{w}' 할 일"))
        return Outcome(True, self._todo_text(self.memory.todos(), "남은 할 일"))

    # --- OBS 방송 ----------------------------------------------------------
    def _do_obs(self, a, u, text) -> Outcome:
        from jarvis.mind.understand import obs_args

        obs = self._part(Kind.STREAM)
        if obs is None:
            return Outcome(False, "OBS 를 조작할 수 없어요. websocket-client 를 설치하고, OBS 도구 > WebSocket 서버 설정에서 서버를 켜 주세요.")
        if not a.get("op"):
            a = obs_args(text) or {"op": "status"}
        op = a["op"]
        gate = {"scene": ("obs_scene", f"OBS 장면을 '{a.get('name', '')}'(으)로 바꿀게요"),
                "start_record": ("obs_record", "OBS 녹화 시작"), "stop_record": ("obs_record", "OBS 녹화 끝내기"),
                "mute": ("obs_mute", f"OBS '{a.get('input', '')}' 소리 {'켜기' if a.get('want') == 'on' else '끄기' if a.get('want') == 'off' else '켜기/끄기'}"),
                "volume": ("obs_mute", f"OBS '{a.get('input', '')}' 소리를 " + (f"{a['percent']}%로" if a.get("percent") is not None else ("줄일게요" if (a.get("step_db") or 0) < 0 else "키울게요"))),
                "source": ("obs_source_show" if a.get("want") == "on" else "obs_source_hide", f"OBS '{a.get('name', '')}' 소스를 " + ("보이게 할까요? 시청자에게 바로 보여요." if a.get("want") == "on" else "숨길게요")),
                "start_stream": ("obs_stream", "OBS 방송을 시작할까요? 시청자에게 바로 보여요."),
                "stop_stream": ("obs_stream", "OBS 방송을 끝낼까요?")}.get(op)
        if gate and not self.gate.allow(*gate):
            return Outcome(False, "알겠어요, OBS 는 그대로 둘게요.")
        try:
            r = obs.call(op=op, name=a.get("name", ""), input=a.get("input", ""), **({"want": a["want"]} if a.get("want") else {}),
                         **({"percent": a["percent"]} if a.get("percent") is not None else {}), **({"step_db": a["step_db"]} if a.get("step_db") else {}))
        except Exception as e:
            if op == "save_replay":
                return Outcome(False, f"리플레이를 저장하지 못했어요. OBS 에서 리플레이 버퍼가 켜져 있어야 해요 (설정 > 출력 > 리플레이 버퍼): {e}")
            return Outcome(False, f"OBS 에 연결하지 못했어요 (OBS 가 켜져 있고 WebSocket 서버가 켜져 있는지 확인): {e}")
        if op == "save_replay" and not r.get("error"):
            return Outcome(True, "리플레이를 저장했어요 (OBS 녹화 폴더에 생겨요).")
        if r.get("error"):
            return Outcome(False, r["error"])
        if op == "status":
            s = [f"방송: {'켜짐 ' + r['stream_time'] if r['streaming'] else '꺼짐'}",
                 f"녹화: {'중 ' + r['record_time'] if r['recording'] else '안 함'}",
                 f"지금 장면: {r['scene'] or '모름'}"]
            return Outcome(True, "\n".join(s))
        if op == "health":   # '방송 끊겨?', '비트레이트 얼마', '프레임 떨어져': OBS 가 주는 숫자만 알려 줌 (원인은 짐작하지 않음)
            def pct_(a_, b_):
                return f" ({a_ / b_ * 100:.1f}%)" if b_ else ""
            lines = []
            if r.get("streaming"):
                lines.append(f"방송 중이에요 ({r.get('stream_time') or '시간 모름'})." + (" 지금 다시 연결하는 중이에요." if r.get("reconnecting") else ""))
                if r.get("duration_ms") and r.get("bytes"):
                    lines.append(f"시작부터 평균 비트레이트: 약 {r['bytes'] * 8 / r['duration_ms']:,.0f}kbps")
                lines.append(f"방송으로 보내면서 빠진 프레임: {int(r.get('skipped') or 0):,}개 / {int(r.get('total') or 0):,}개" + pct_(r.get("skipped") or 0, r.get("total") or 0))
            else:
                lines.append("지금 방송 중이 아니에요.")
            if r.get("render_total"):
                lines.append(f"화면 그리면서 빠진 프레임: {int(r.get('render_skipped') or 0):,}개 / {int(r['render_total']):,}개" + pct_(r.get("render_skipped") or 0, r["render_total"]))
            if r.get("fps") is not None:
                lines.append(f"지금 FPS: {float(r['fps']):.0f}")
            return Outcome(True, "\n".join(lines))
        if op == "mics":   # '마이크 꺼져 있어?': 음소거 여부만 봄 (GetInputMute)
            ms = r.get("mics") or []
            if not ms:
                return Outcome(True, "OBS 에서 이름에 마이크·mic 가 들어간 입력을 못 찾았어요.")
            return Outcome(True, "OBS 마이크: " + ", ".join(f"{n} {'음소거 중' if mu else '켜져 있음'}" for n, mu in ms))
        if op == "record_dir":
            return Outcome(True, f"OBS 녹화는 {r.get('dir') or '(OBS 설정 > 출력 > 녹화 경로)'} 에 저장돼요.")
        if op == "scenes":
            return Outcome(True, f"장면 {len(r['scenes'])}개 (지금: {r['scene']}): " + ", ".join(r["scenes"]))
        if op == "scene":
            return Outcome(True, f"장면을 '{r['scene']}'(으)로 바꿨어요.")
        if op == "mute":
            return Outcome(True, f"'{r['input']}' 소리를 {'껐어요' if r['muted'] else '켰어요'}.")
        if op == "source":
            return Outcome(True, f"'{r['scene']}' 장면의 '{r['source']}' 소스를 {'보이게 했어요' if r['enabled'] else '숨겼어요'}.")
        if op == "volume":
            if "percent" in r:
                return Outcome(True, f"OBS '{r['input']}' 소리를 {r['percent']}%로 맞췄어요.")
            if r["db"] == r["was"]:
                return Outcome(True, f"OBS '{r['input']}' 소리는 이미 {'가장 커요 (0 dB)' if r['db'] >= 0 else '가장 작아요'}. 그대로 뒀어요.")
            return Outcome(True, f"OBS '{r['input']}' 소리를 {r['was']} dB에서 {r['db']} dB로 {'줄였어요' if r['db'] < r['was'] else '키웠어요'}.")
        done = {"start_stream": "방송을 시작했어요.", "stop_stream": "방송을 끝냈어요.", "start_record": "녹화를 시작했어요.",
                "stop_record": "녹화를 끝냈어요." + (f" 파일: {r['outputPath']}" if r.get("outputPath") else "")}
        return Outcome(True, done.get(op, "했어요."))

    # --- 뉴스 ---------------------------------------------------------------
    def news_lines(self, topic: str, k: int = 5) -> list[dict]:
        part = self._part(Kind.NEWS)
        if part is None:
            return []
        try:
            return part.call(query=(topic + " 뉴스").strip() if topic else "", k=k)
        except Exception as e:
            log.info("뉴스 못 찾음: %s", e)
            return []

    def _do_news(self, a, u, text) -> Outcome:
        from jarvis.mind.understand import news_args

        if "topic" not in a:
            a = news_args(text)
        topic = str(a.get("topic", "")).strip()
        items = self.news_lines(topic, int(a.get("count") or 6))   # '주요 뉴스 3개': 3개만
        if not items:
            return Outcome(False, f"{topic + ' ' if topic else ''}뉴스를 찾지 못했어요 (인터넷 연결 확인).")
        lines = [f"{topic + ' ' if topic else ''}뉴스 {len(items)}개 (출처 링크 포함):"]
        for i, n in enumerate(items, 1):
            lines.append(f"{i}. {n['title']}" + (f" - {n['source']}" if n.get("source") else "") + f"\n   {n['url']}")
        lang = self._part(Kind.LANGUAGE)
        if lang is not None and re.search(r"(요약|정리)", text):
            try:
                ctx = "\n".join(f"- {n['title']}: {n['body']}" for n in items)
                summ = str(lang.call(mode="chat", text="아래 뉴스 제목과 첫 문장만 보고 세 줄로 요약해. 없는 내용은 쓰지 마.", context=ctx))
                lines = [f"요약:\n{summ}", ""] + lines
            except Exception:
                pass
        return Outcome(True, "\n".join(lines))

    # --- 화면에서 선택한 글 ---------------------------------------------------
    def _do_selection(self, a, u, text) -> Outcome:
        """선택해 둔 글을 Ctrl+C 로 복사해서 그 글로 일한다. 원래 복사해 둔 글은 끝나고 되돌리지 않는다 (알려 줌)."""
        import time as t_

        ctl = self._part(Kind.ACT)
        if ctl is None:
            return Outcome(False, "키보드를 쓸 수 없어서 선택한 글을 가져올 수 없어요. Ctrl+C 로 복사하신 뒤 '복사한 거 …'라고 해 주세요.")
        if not self.gate.allow("copy_keys", "선택한 글을 가져오려고 Ctrl+C 를 누를게요 (복사해 둔 글이 바뀌어요)"):
            return Outcome(False, "알겠어요.")
        ctl.call(op="hotkey", key="ctrl+c")
        t_.sleep(0.3)
        return self._do_clipboard({"task": a.get("task") or text}, u, text)

    # --- 복사해 둔 글 -----------------------------------------------------
    def _do_clipboard(self, a, u, text) -> Outcome:
        from jarvis.core.clipboard import read_text

        clip = (self.clipboard_reader or read_text)().strip()
        if not clip:
            return Outcome(False, "복사해 둔 글이 없어요. 글을 복사(Ctrl+C)한 뒤 다시 말해 주세요.")
        task = str(a.get("task") or text)
        lang = self._part(Kind.LANGUAGE)
        if lang is None:
            return Outcome(False, "언어 부품이 꺼져 있어서 복사한 글을 다룰 수 없어요. 복사한 글:\n" + clip[:1500])
        kw = {"stream": self.stream_cb} if self.stream_cb is not None else {}
        ctx = self._context_for_chat(task) + "\n\n[정결 님이 복사해 둔 글]\n" + clip[:12000]
        return Outcome(True, str(lang.call(mode="chat", text=task, context=ctx, **kw)))

    def _do_learn(self, a, u, text) -> Outcome:
        if self.learner is None:
            return Outcome(False, "배우기 기능이 준비되지 않았어요.")
        topic = (a.get("topic") or u.get("topic") or u.get("goal") or text).strip()
        rep = self.learner.learn(topic)
        return Outcome(bool(rep.pages), rep.summary())

    def _feedback(self, fb: float, said: str = "") -> str:
        if self.data_dir is not None:
            from jarvis.mind.corpus import append

            append(self.data_dir, "chat", {"feedback": fb})
        if self.last_action_episode is None:
            return "알겠어요."
        ep = self.memory.get(self.last_action_episode)
        if ep is None:
            return "알겠어요."
        actual = (fb + 1) / 2  # -1 -> 0, 1 -> 1
        sig = self.reward.evaluate(ep.predicted or 0.5, actual, 0, user_feedback=fb)
        self.memory.update_outcome(ep.id, actual, sig.error, max(sig.importance, 0.7))
        if ep.action.startswith("run_skill:"):
            self.skills.record(ep.action.split(":", 1)[1], fb > 0)
        if fb > 0:
            return "천만에요." if re.fullmatch(r"\s*(자비스\s*(야|아)?\s*,?\s*)?(고마워|고마워요|고맙다|고맙습니다|감사|감사해|감사해요|감사합니다|땡큐|thank\s*you|thanks)\s*(자비스\s*(야|아)?)?\s*[.!~]*\s*", said, re.I) else "고마워요, 기억해 둘게요."
        return "알겠어요. 다음엔 다르게 해 볼게요."
