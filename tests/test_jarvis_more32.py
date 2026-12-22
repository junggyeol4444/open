"""대화와 스스로 배우기: 고쳐 주시면 다시 대답하고 고친 대답으로 배우기, 자체 모델 상태 묻기, 기한 다가온 할 일 먼저 말하기."""
import time
from datetime import datetime, timedelta

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part
from jarvis.mind.corpus import read
from jarvis.mind.thinker import is_correction
from jarvis.selflm.data import examples


class ChatLang(Part):
    kind = Kind.LANGUAGE
    name = "chat-lang"
    needs = Needs(1, 0)

    def __init__(self, answers):
        super().__init__(None)
        self.answers = list(answers)
        self.calls = []

    def _call(self, mode, text="", content="", context="", **kw):
        self.calls.append((mode, text, context))
        if mode == "understand":
            return {"intent": "chat", "goal": text, "topic": "", "args": {}, "feedback": 0}
        if mode == "json":
            return {"ideas": []}
        return self.answers.pop(0)


def test_is_correction():
    assert is_correction("아니, 내 생일은 3월 5일이야")
    assert is_correction("그게 아니라 TowerCore 말한 거야")
    assert not is_correction("아니야")              # 고칠 내용이 없으면 그냥 지적(feedback)
    assert not is_correction("아니 근데 오늘 날씨 어때")   # 말 돌리기
    assert not is_correction("아니, 메일 보여줘")     # 새 부탁


def test_correction_reanswers_and_feeds_training(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    lang = ChatLang(["정결 님 생일은 4월이에요.", "죄송해요, 3월 5일이 맞네요. 정결 님 생일은 3월 5일이에요."])
    j.registry.add(lang)
    first = j.handle("내 생일 언제였지?")
    assert first == "정결 님 생일은 4월이에요."
    out = j.handle("아니, 내 생일은 3월 5일이야")
    assert out.startswith("죄송해요, 3월 5일이 맞네요")
    ctx = lang.calls[-1][2]
    assert "[처음 질문]\n내 생일 언제였지?" in ctx and "4월이에요" in ctx and "3월 5일이야" in ctx
    fixes = list(read(cfg.data_dir, "fix"))
    assert fixes[0]["user"] == "내 생일 언제였지?" and fixes[0]["wrong"] == "정결 님 생일은 4월이에요."
    ex = list(examples(cfg.data_dir))
    answers = [a.decode() for m, p, a in ex]
    assert answers.count("죄송해요, 3월 5일이 맞네요. 정결 님 생일은 3월 5일이에요.") == 2   # 두 번 넣어 무겁게
    assert "정결 님 생일은 4월이에요." not in answers                                      # 틀린 대답은 안 배움
    # 앞 대답은 틀린 걸로 기록
    acts = [e for e in j.memory.recent(20) if e.kind == "action"]
    assert acts and (acts[0].actual or 0) < 0.5
    j.close()


def test_correction_only_after_chat(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    lang = ChatLang(["그냥 대답"])
    j.registry.add(lang)
    j.handle("3 더하기 4")            # 계산(chat 아님)
    assert j.thinker.last_chat is None
    j.handle("아니, 그건 틀렸고 7이 맞아")   # 고칠 대화가 없으니 평소처럼
    assert not list(read(cfg.data_dir, "fix"))
    j.close()


def test_selflm_status(cfg):
    from jarvis.mind.corpus import append

    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    append(cfg.data_dir, "fix", {"user": "q", "wrong": "w", "note": "n", "right": "r"})
    out = j.handle("자체 모델 얼마나 컸어?")
    assert "배움 재료 창고" in out and "고쳐 주신 대화 1개" in out
    j.close()


def test_due_todo_spoken_first(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    now = datetime(2026, 12, 22, 10, 0)
    j.memory.add_todo("견적서 보내기", (now + timedelta(hours=5)).timestamp())
    j.memory.add_todo("택배 반품", (now - timedelta(hours=30)).timestamp())
    j.memory.add_todo("다음 달 일", (now + timedelta(days=10)).timestamp())
    ini = j.proactive.initiative
    lines = ini.situation(now)
    assert any(l.startswith("할 일(기한 12-22 15:00): 견적서 보내기") for l in lines)
    says = [i.say for i in ini.rules(now)]
    assert "'견적서 보내기' 할 일 기한이 오늘 15:00이에요." in says
    assert any(s.startswith("'택배 반품' 할 일 기한이 12월 21일 04:00로 지났어요.") for s in says)
    assert not any("다음 달 일" in s for s in says)
    j.registry.add(ChatLang([]))
    said = ini.tick(now.timestamp())
    assert any("견적서 보내기" in s for s in said)
    assert not any("견적서 보내기" in s for s in ini.tick(now.timestamp() + 60))   # 24시간 안에 다시 안 함
    j.close()
