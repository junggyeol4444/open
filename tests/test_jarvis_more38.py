"""다섯 번째 바퀴: 잊기는 먼저 묻고 숨기기(지우지 않음)·되살리기, 화면 조작 중 '그만', 메일 첨부 저장."""
import email
from email.message import EmailMessage
from pathlib import Path

from test_features import FakeHand, FakeLanguage
from test_jarvis_more33 import BoxUia

from jarvis.app import Jarvis
from jarvis.commands import run_command
from jarvis.core.part import Kind, Needs, Part
from jarvis.mind import mailattach
from jarvis.mind.understand import rule_understand
from jarvis.parts.mail import _attachment_parts


def test_forget_routing():
    assert rule_understand("잊은 기억 보여줘")["args"]["hidden"] is True
    assert rule_understand("2번 기억 다시 살려줘")["args"] == {"number": 2}
    assert rule_understand("3번 복구해줘")["intent"] != "memory_restore"


def test_forget_asks_hides_and_restores(cfg):
    asked, answer = [], {"v": False}
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or answer["v"])
    j.memory.remember_fact("내 생일은 3월 4일")
    j.memory.remember_fact("동생 생일은 5월")
    assert "잊지 않았어요" in j.handle("생일 잊어줘")
    assert "2개를 잊을까요" in asked[-1] and "동생 생일은 5월" in asked[-1]
    assert len(j.memory.fact_rows("생일")) == 2
    answer["v"] = True
    out = j.handle("생일 잊어줘")
    assert "2개를 잊었어요" in out and "숨겨" in out
    assert j.memory.fact_rows("생일") == [] and not j.memory.facts("생일", k=5)
    # 지우지 않고 남아 있음
    assert j.memory.db.execute("SELECT COUNT(*) FROM long_term WHERE text LIKE '%생일%'").fetchone()[0] == 2
    out = j.handle("잊은 기억 보여줘")
    assert "잊은 기억 2개" in out and "1. 동생 생일은 5월" in out
    assert "다시 기억할게요: 동생 생일은 5월" in j.handle("1번 기억 다시 살려줘")
    assert [r[2] for r in j.memory.fact_rows("생일")] == ["동생 생일은 5월"]
    j.close()


def test_forget_by_number_and_remember_again_unhides(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.memory.remember_fact("차는 아반떼")
    j.memory.remember_fact("고양이 이름은 나비")
    j.handle("나에 대해 뭐 기억해?")
    assert "1개를 잊었어요" in j.handle("2번 기억 잊어줘")
    assert [r[2] for r in j.memory.fact_rows()] == ["고양이 이름은 나비"]
    assert j.memory.remember_fact("차는 아반떼") is True   # 다시 기억하라고 하면 다시 보임
    assert len(j.memory.fact_rows()) == 2
    j.close()


def test_forget_is_asked():
    from jarvis.safety.permissions import Level, classify

    assert classify("forget_fact", "기억") is Level.ASK
    assert classify("forget", "기억 지워줘") is Level.AUTO   # 들어올 때는 안 묻고, 숨기기 전에 한 번만 물음
    assert classify("mail_attachment_risky", "x") is Level.ASK
    assert classify("mail_attachment_save", "x") is Level.NOTIFY


class StopLang(FakeLanguage):
    """두 번째 생각할 때 정결 님이 '그만'을 친 것처럼."""

    def __init__(self, script, j_ref):
        super().__init__(script)
        self.j_ref = j_ref
        self.n = 0

    def _call(self, mode, text="", context="", **kw):
        if mode == "decide":
            self.n += 1
            if self.n == 2:
                assert run_command(self.j_ref["j"], "그만").startswith("멈출게요")
        return super()._call(mode, text=text, context=context, **kw)


def test_stop_word_stops_agent_before_next_step(cfg):
    ref = {}
    lang = StopLang([{"do": "click", "number": 2}, {"do": "click", "number": 1}, {"do": "done", "why": "됨"}], ref)
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    ref["j"] = j
    hand = FakeHand()
    for p in (lang, hand, BoxUia(cfg)):
        j.registry.add(p)
    out = j.handle("화면에서 찾기 버튼 눌러줘")
    assert "'그만'이라고 하셔서 멈췄어요" in out and len(hand.done) == 1
    assert not j.thinker.agent.running
    j.close()


def test_stop_word_when_idle(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    assert run_command(j, "그만") is None          # 화면 조작 중이 아니면 보통 말로
    assert "없어요" in run_command(j, "/그만")
    j.close()


def _mail_with(files):
    msg = EmailMessage()
    msg["From"] = "a@example.com"
    msg["Subject"] = "자료"
    msg.set_content("본문")
    for name, data in files:
        msg.add_attachment(data, maintype="application", subtype="octet-stream", filename=name)
    return email.message_from_bytes(msg.as_bytes())


def test_attachment_parts_and_names():
    parts = _attachment_parts(_mail_with([("견적서.pdf", b"%PDF"), ("설치.exe", b"MZ")]))
    assert parts == [("견적서.pdf", b"%PDF"), ("설치.exe", b"MZ")]
    assert mailattach.safe_name("../../Windows/a.exe") == "a.exe"
    assert mailattach.safe_name('a<b>:c?.txt') == "a_b__c_.txt"
    assert mailattach.safe_name("CON.txt") == "_CON.txt"
    assert mailattach.is_risky("사진.jpg.exe") and mailattach.is_risky("a.JS ") and not mailattach.is_risky("a.pdf")


def test_save_never_overwrites(tmp_path):
    (tmp_path / "a.pdf").write_bytes(b"old")
    saved = mailattach.save(tmp_path, [("a.pdf", b"new"), ("a.pdf", b"new2")])
    assert [p.name for p in saved] == ["a (2).pdf", "a (3).pdf"]
    assert (tmp_path / "a.pdf").read_bytes() == b"old" and not list(tmp_path.glob("*.part"))


class AttachMail(Part):
    kind = Kind.MAIL
    name = "attach-mail"
    needs = Needs(1, 0)

    def __init__(self, files):
        super().__init__(None)
        self.files = files

    def _call(self, op="recent", **kw):
        if op == "attachments":
            return list(self.files)
        if op == "read":
            return {"from": "김팀장", "subject": "자료", "text": "본문", "attachments": [f for f, _ in self.files]}
        return {"items": [{"account": "n", "uid": "1", "sender": "김팀장", "subject": "자료", "date": "12-23 09:00"}], "errors": []}


def test_mail_attach_save_flow(cfg, tmp_path):
    asked, answer = [], {"v": False}
    cfg.connect.mail_attach_dir = str(tmp_path / "첨부")
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or answer["v"])
    j.registry.add(AttachMail([("견적서.pdf", b"%PDF-1"), ("설치.exe", b"MZ")]))
    assert "몇 번 메일" in j.handle("첨부 파일 저장해줘")
    j.handle("메일 확인해줘")
    out = j.handle("1번 메일 첨부 파일 저장해줘")
    # 실행 파일은 물어보고, 아니라고 하면 PDF 만 저장
    assert len(asked) == 1 and "실행될 수 있는" in asked[0] and "설치.exe" in asked[0] and "견적서" not in asked[0]
    assert "1개를" in out and "견적서.pdf" in out
    assert sorted(p.name for p in (tmp_path / "첨부").iterdir()) == ["견적서.pdf"]
    answer["v"] = True
    j.handle("1번 메일 읽어줘")
    out = j.handle("첨부 파일 받아줘")   # 방금 읽은 메일
    assert "2개를" in out
    assert sorted(p.name for p in (tmp_path / "첨부").iterdir()) == ["견적서 (2).pdf", "견적서.pdf", "설치.exe"]
    out = j.handle("1번 메일 첨부 견적서.pdf만 저장해줘")
    assert "견적서 (3).pdf" in out and "설치" not in out
    j.close()
