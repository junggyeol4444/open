"""목소리 바꾸기, 환율, 방송 공지 초안."""

import wave

from jarvis.app import Jarvis
from jarvis.config import load_config
from jarvis.core.part import Kind, Needs, Part


def test_voice_switch_asks_and_saves(cfg):
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or True)
    out = j.handle("남자 목소리로 바꿔줘")
    assert "ko-KR-InJoonNeural" in out and "Microsoft 서버" in asked[0]
    assert cfg.parts.tts_engine == "edge"
    tuned = (cfg.home / "tuned.toml").read_text(encoding="utf-8")
    assert 'tts_engine = "edge"' in tuned and "InJoon" in tuned
    assert "1.2 배" in j.handle("더 빠르게 말해")
    assert "말할 글이 PC 밖으로 나가지 않아요" in j.handle("기본 목소리로 돌려줘") and cfg.parts.tts_engine == "windows"
    j.close()


def test_voice_switch_declined(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: False)
    assert "그대로" in j.handle("여자 목소리로 바꿔줘") and cfg.parts.tts_engine == "windows"
    j.close()


def test_edge_speak_only_when_chosen(cfg, tmp_path):
    from jarvis.parts.speak import EdgeSpeak

    got = {}

    def fetch(text, voice, speed):
        got.update(text=text, voice=voice, speed=speed)
        return b"mp3"

    def decode(mp3, path):
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(24000)
            w.writeframes(b"\x00\x00" * 2400)
        return path

    e = EdgeSpeak(cfg, fetch=fetch, decode=decode)
    cfg.parts.tts_engine = "windows"
    assert e.available() is False   # 고르지 않으면 안 씀 (글이 밖으로 나가니까)
    cfg.parts.tts_engine, cfg.parts.tts_voice, cfg.parts.tts_speed = "edge", "ko-KR-InJoonNeural", 1.2
    assert e.available() is True
    e.start()
    assert e.call(text="안녕", play=False) is False
    assert got == {"text": "안녕", "voice": "ko-KR-InJoonNeural", "speed": 1.2}


def test_fx(cfg):
    seen = []

    def get(url):
        seen.append(url)
        return {"date": "2026-12-19", "base": url.split("/")[-2], "quote": url.split("/")[-1], "rate": 1450.5}

    j = Jarvis(cfg, register_parts=False)
    j.thinker.fx_get = get
    out = j.handle("100달러는 몇 원이야")
    assert seen[-1].endswith("/v2/rate/USD/KRW") and "145,050 KRW" in out and "2026-12-19 기준" in out
    j.thinker.fx_get = lambda url: {"status": 404, "message": "not found"}
    assert "못 받아" in j.handle("엔화 환율")
    j.close()


class NoticeLang(Part):
    kind = Kind.LANGUAGE
    name = "notice"
    needs = Needs(1, 0)
    seen = {}

    def _call(self, mode, text="", context="", **kw):
        if mode == "understand":
            return {"intent": "chat", "goal": text, "topic": "", "args": {}, "feedback": 0}
        NoticeLang.seen = {"text": text, "context": context}
        return "📢 금요일은 휴방이에요!"


def test_notice_draft(cfg):
    j = Jarvis(cfg, register_parts=False)
    j.registry.add(NoticeLang(None))
    out = j.handle("금요일 휴방 공지 초안 만들어줘")
    assert "올리지 않았어요" in out and "휴방" in out
    assert "지어내지 말고" in NoticeLang.seen["text"] and "금요일 휴방" in NoticeLang.seen["context"]
    j.close()


def test_fx_not_confused_with_donations():
    from jarvis.mind.understand import rule_understand as r

    assert r("오늘 후원 얼마야")["intent"] == "stream_chat"
    assert r("후원 1000원 얼마")["intent"] != "fx"
    assert r("엔진 얼마야")["intent"] != "fx"


def test_mail_sentence_not_taken_as_units():
    """CI 실제 메일 시험에서 '메일'의 '일'을 단위로 읽어 '10분 = 0.006944일'로 답했던 것."""
    from jarvis.mind.calc import convert
    from jarvis.mind.understand import rule_understand as r

    t = "jarvisfriend@jarvis.test 으로 오늘 회의에 10분 늦는다고 메일 보내줘"
    assert convert(t) is None and r(t)["intent"] == "mail"
