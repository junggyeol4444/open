"""복사 기록, 자주 쓰는 문구, 글자 수, 나라별 시간, 절전 권한 함수 모양."""
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part
from jarvis.mind.understand import rule_understand as r


@pytest.fixture
def j(cfg):
    jj = Jarvis(cfg, register_parts=False)
    yield jj
    jj.close()


def test_secret_filter():
    from jarvis.mind.cliphist import looks_secret

    assert looks_secret("Xk9$mP2!qLw")            # 비밀번호처럼 보임
    assert looks_secret("ghp_A1b2C3d4E5f6G7h8")    # 토큰
    assert looks_secret("1234 5678 9012 3456")     # 카드 번호
    assert not looks_secret("안녕하세요 오늘 방송 8시")
    assert not looks_secret("https://chzzk.naver.com/live/abc123XYZ")
    assert not looks_secret("TowerCore")


def test_clip_history_poll():
    from jarvis.mind.cliphist import ClipHistory

    board = {"seq": 1, "text": "처음", "ex": False}
    h = ClipHistory(read=lambda: board["text"], seq=lambda: board["seq"], excluded=lambda: board["ex"])
    h._last_seq, h._last_text = 1, "처음"
    h.poll()
    assert h.items == type(h.items)([]) or not h.items          # 켤 때 있던 것은 안 남김
    for i, t in enumerate(["방송 제목 후보", "Xk9$mP2!qLw", "마크 서버 주소 play.example.kr"], 2):
        board.update(seq=i, text=t)
        h.poll()
    board.update(seq=10, text="비밀번호 관리자에서 복사", ex=True)
    h.poll()
    texts = [t for _, t in h.newest_first()]
    assert texts == ["마크 서버 주소 play.example.kr", "방송 제목 후보"] and h.skipped == 2


def test_clip_history_commands_not_logged(j):
    from jarvis.mind.cliphist import ClipHistory

    board = {"seq": 1, "text": ""}
    h = ClipHistory(read=lambda: board["text"], seq=lambda: board["seq"], excluded=lambda: False)
    j.cliphist = h
    assert "꺼져 있어요" in j.handle("복사 기록 보여줘")
    h.start()
    board.update(seq=2, text="비공개 메모 내용")
    h.poll()
    out = j.handle("아까 복사한 거 보여줘")
    assert "비공개 메모 내용" in out
    assert j.thinker.last_private
    eps = j.memory.recent(20)
    assert not any("비공개 메모 내용" in f"{e.context}{e.action}{e.meta}" for e in eps)
    corpus = list((j.cfg.data_dir / "corpus").rglob("*.jsonl")) if (j.cfg.data_dir / "corpus").exists() else []
    assert not any("비공개 메모 내용" in f.read_text(encoding="utf-8") for f in corpus)
    copied = []
    j.thinker.clipboard_writer = lambda t: copied.append(t) or True
    assert "1번을 다시 복사" in j.handle("복사 기록 1번 다시 복사해줘") and copied == ["비공개 메모 내용"]
    assert "지웠어요" in j.handle("복사 기록 꺼줘") and not h.items


class FakeKeys(Part):
    kind = Kind.ACT
    name = "fake-keys"
    needs = Needs()
    pressed = []

    def _call(self, op=None, key=None, **kw):
        FakeKeys.pressed.append((op, key))
        return True


def test_snippets(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    copied = []
    j.thinker.clipboard_writer = lambda t: copied.append(t) or True
    assert "저장했어요" in j.handle("상용구 저장해줘: 방송 인사말 = 안녕하세요, 천마입니다!")
    assert r("방송 인사말 붙여넣어줘")["intent"] == "snippet"          # 저장한 이름은 '문구' 없이도 알아들음
    assert r("아무거나 붙여넣어줘")["intent"] != "snippet"
    j.registry.add(FakeKeys(None))
    out = j.handle("방송 인사말 붙여넣어줘")
    assert copied == ["안녕하세요, 천마입니다!"] and ("hotkey", "ctrl+v") in FakeKeys.pressed and "보내기" in out
    assert "방송 인사말" in j.handle("상용구 목록 보여줘")
    assert "바꿔 저장" in j.handle("상용구 저장해줘: 방송 인사말 = 반갑습니다")
    assert "뺐어요" in j.handle("방송 인사말 문구 지워줘")
    import json

    d = json.loads((j.cfg.data_dir / "snippets.json").read_text(encoding="utf-8"))
    assert d["items"] == {} and [x["text"] for x in d["removed"]] == ["안녕하세요, 천마입니다!", "반갑습니다"]
    j.close()


def test_charcount(j):
    j.thinker.clipboard_reader = lambda: "안녕 하세요\n두 번째 줄"
    out = j.handle("복사한 글 글자 수 세줘")
    assert "공백 포함 13자" in out and "공백 빼고 9자" in out and "2줄" in out
    assert "공백 포함 5자" in j.handle('"안녕하세요" 몇 글자야')


def test_worldtime_answers():
    from jarvis.mind.worldtime import answer

    now = datetime(2026, 12, 22, 8, 0, tzinfo=ZoneInfo("Asia/Seoul"))
    assert answer("일본은 지금 몇 시야", now) == "일본은 지금 12/22(화) 오전 8시예요 (한국과 시간이 같아요)."
    assert "14시간 늦어요" in answer("뉴욕은 지금 몇 시야", now)
    assert "13시간 늦어요" in answer("뉴욕은 지금 몇 시야", datetime(2026, 7, 1, 8, tzinfo=ZoneInfo("Asia/Seoul")))  # 서머타임
    assert answer("뉴욕 오후 3시는 한국 몇 시야", now) == "뉴욕 12/21(월) 오후 3시는 한국 12/22(화) 오전 5시예요."
    assert answer("한국 밤 10시는 LA 몇 시야", now) == "한국 12/22(화) 오후 10시는 LA 12/22(화) 오전 5시예요."
    assert "여러 개" in answer("미국은 지금 몇 시야", now)
    assert answer("미국 동부는 지금 몇 시야", now).startswith("미국 동부는 지금")


def test_worldtime_routing():
    assert r("일본은 지금 몇 시야")["intent"] == "worldtime"
    assert r("지금 몇 시야")["intent"] != "worldtime"
    assert r("몇시까지 방송해요?")["intent"] != "worldtime"
    assert r("복사한 거 요약해줘")["intent"] == "clipboard"
