"""선생(Qwen3)에게 배울 거리 만들기 (지식 증류 공부).

정결 님과의 실제 대화만으로는 자체 모델이 배울 재료가 너무 적다. 그래서 PC 를 안 쓸 때
선생에게 정결 님이 할 법한 말과 질문을 만들게 하고, 그 말에 대한 선생의 답(이해 결과, 대답)을 받아
배움 재료 창고(corpus/teacher)에 쌓는다. 큰 모델 답으로 작은 모델을 가르치는 방법 (지식 증류,
TinyStories 처럼 큰 모델이 만든 글로 작은 모델 학습).

- 이해(understand): 여러 종류의 요청 문장 -> 선생의 이해 결과(JSON)
- 대화(chat): 정결 님 관심 주제의 질문 -> 선생의 대답
주제는 기억(사실·습관)과 스스로 배운 분야에서 가져온다. 하루 한도(study_per_day)를 넘지 않는다.
선생 답은 OllamaLanguage 가 부를 때마다 알아서 창고에 남기므로 여기서는 부르기만 한다.
"""

from __future__ import annotations

from jarvis.core.atomic import write_json
import json
import logging
import random
import time
from pathlib import Path

log = logging.getLogger(__name__)

_KINDS = ("대화·질문", "웹 검색", "웹 페이지 읽기", "화면 보기", "코드 짜기·실행", "화면에서 직접 조작", "기억해 달라는 말",
          "잊어 달라는 말", "몇 분 뒤 알림", "프로그램 열기·단축키", "브라우저에서 해 달라는 일", "매일·매주 반복 예약",
          "프로젝트 폴더 고치기", "어떤 주제 공부", "메일 확인·읽기·보내기·답장", "일정 보기·추가·취소", "집 전등·에어컨 켜고 끄기",
          "잘했다·틀렸다 같은 칭찬·지적")


class Study:
    def __init__(self, data_dir: Path, teacher, memory=None, topics=None) -> None:
        self.data_dir = Path(data_dir)
        self.teacher = teacher
        self.memory = memory
        self.extra_topics = list(topics or [])
        self.state_path = self.data_dir / "selflm" / "study.json"

    def _state(self) -> dict:
        today = time.strftime("%Y-%m-%d")
        if self.state_path.exists():
            st = json.loads(self.state_path.read_text(encoding="utf-8"))
            if st.get("day") == today:
                return st
        return {"day": today, "done": 0, "understand": 0, "chat": 0}

    def _save(self, st: dict) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        write_json(self.state_path, st, ensure_ascii=False)

    def topics(self) -> list[str]:
        out = list(self.extra_topics)
        if self.memory is not None:
            try:
                for f in self.memory.facts(None, k=40):
                    out.append(f[:40])
            except Exception:
                pass
        learned = self.data_dir / "corpus" / "web"
        if learned.exists():
            from jarvis.mind.corpus import read

            for r in list(read(self.data_dir, "web"))[-30:]:
                if r.get("title"):
                    out.append(str(r["title"])[:40])
        return out or ["일상", "컴퓨터", "마인크래프트 플러그인", "인터넷 방송", "날씨", "요리", "게임", "파이썬"]

    def _items(self, ask: str, n: int) -> list[str]:
        d = self.teacher.call(mode="json", text=ask + f'\nJSON: {{"items": [문장 {n}개]}}')
        items = d.get("items", []) if isinstance(d, dict) else []
        return [str(x).strip() for x in items if isinstance(x, (str, int, float)) and str(x).strip()][:n]

    def run(self, minutes: float = 20.0, per_day: int = 400, should_stop=None, batch: int = 12) -> dict:
        st = self._state()
        end = time.monotonic() + 60 * minutes
        rnd = random.Random(time.time())
        made = {"understand": 0, "chat": 0, "errors": 0}
        while time.monotonic() < end and st["done"] < per_day:
            if should_stop is not None and should_stop():
                made["stopped"] = True
                break
            topic = rnd.choice(self.topics())
            try:
                if st["understand"] <= st["chat"] * 2:  # 이해 2 : 대화 1 (이해가 짧고 넘겨받기 쉬움)
                    kinds = ", ".join(rnd.sample(_KINDS, 5))
                    utts = self._items(f"한국인 사용자가 PC 비서 '자비스'에게 할 법한 짧은 요청·말을 만들어라. 종류를 섞어라: {kinds}. "
                                       f"주제 예: {topic}. 존댓말·반말을 섞고, 서로 다르게.", batch)
                    for u in utts:
                        self.teacher.call(mode="understand", text=u)
                        st["understand"] += 1
                        made["understand"] += 1
                        st["done"] += 1
                        if st["done"] >= per_day or time.monotonic() >= end:
                            break
                else:
                    qs = self._items(f"'{topic}'에 대해 한국인이 비서에게 물어볼 법한 짧은 질문을 만들어라. 서로 다르게.", max(3, batch // 3))
                    for q in qs:
                        self.teacher.call(mode="chat", text=q, context="")
                        st["chat"] += 1
                        made["chat"] += 1
                        st["done"] += 1
                        if st["done"] >= per_day or time.monotonic() >= end:
                            break
            except Exception as e:
                made["errors"] += 1
                log.info("공부 재료 만들기 실패: %s", e)
                if made["errors"] >= 5:
                    break
            self._save(st)
        self._save(st)
        made["today"] = st["done"]
        return made
