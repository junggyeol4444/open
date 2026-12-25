"""한꺼번에 바퀴(35): 일상에서 섞어 쓰는 말 160개를 넣어 보고 엉뚱하게 간 것을 고침."""
from datetime import datetime, timedelta

from jarvis.app import Jarvis
from jarvis.mind.plan import looks_multi
from jarvis.mind.understand import rule_understand
from tests.fakemail import RMail
from tests.test_jarvis_more47 import Hand
from tests.test_jarvis_more49 import ev
from tests.test_jarvis_more52 import VHome
from tests.test_jarvis_more55 import EditCal


def _j(cfg, asked=None):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: (asked.append(q) if asked is not None else None) or True)
    return j


def test_state_words_do_not_move_devices(cfg):
    j = _j(cfg)
    h = VHome()
    j.registry.add(h)
    for t, want in [("방이 너무 어두워", "불을 켤까요"), ("더워", "에어컨을 켤까요"), ("추워", "난방을 켤까요"),
                    ("에어컨 너무 세", "1도 올릴게요"), ("나 나간다", "다녀오세요"), ("다녀왔어", "어서 오세요"),
                    ("일어났어", "좋은 아침"), ("내일 일찍 일어나야 돼", "몇 시에 깨워"), ("피곤해", "말 걸지 마")]:
        assert want in j.handle(t), t
    assert h.calls == []   # 상태를 말한 것만으로 기기를 움직이지 않음
    assert rule_understand("추워?")["intent"] == "weather"   # 물음은 날씨
    j.close()


def test_snooze_music_volume_routes():
    for t in ("10분만 더 잘게", "스누즈", "알람 끄고 10분 뒤에 다시"):
        assert rule_understand(t)["intent"] == "snooze", t
    assert rule_understand("노래 꺼")["args"]["op"] == "media_stop"   # 전에는 '노래' 프로그램을 닫으려 했음. 93묶음부터 정지 키 (재생/멈춤 키는 멈춰 있으면 틀어서)
    assert rule_understand("소리 너무 커")["args"] == {"op": "volume_down", "amount": 10}
    assert rule_understand("소리 너무 작아")["args"]["op"] == "volume_up"
    assert rule_understand("조용한 음악")["args"]["op"] == "play_search"
    assert rule_understand("지금 몇 도야")["intent"] == "weather"
    assert rule_understand("모레 몇 시에 끝나")["args"]["op"] == "last"


def test_bare_system_words():
    r = rule_understand
    assert r("밝기 올려")["args"] == {"op": "brightness", "step": 20}
    assert r("밝기 50으로")["args"] == {"op": "brightness", "value": 50}
    assert r("재부팅")["args"]["op"] == "restart"
    assert r("잠금")["args"]["op"] == "lock"
    assert r("절전 모드")["args"]["op"] == "sleep"
    assert r("볼륨 30")["args"] == {"op": "volume_set", "value": 30}
    assert r("다크 모드")["args"]["page"] == "colors"
    assert r("거실 불 밝기 50으로")["args"]["action"] == "brightness"


def test_mail_by_name_and_reply_safety(cfg):
    asked = []
    j = _j(cfg, asked)
    m = RMail()
    j.registry.add(m)
    assert "회의 시간 변경" in j.handle("김팀장 메일 읽어줘")
    assert "배송 출발" in j.handle("쿠팡 메일 뭐래")
    # 말한 사람과 방금 읽은 메일의 보낸 사람이 다르면 답장하지 않음 (전에는 쿠팡에 보냈음)
    out = j.handle("김팀장한테 답장 보내줘")
    assert "쿠팡" in out and m.sent == []
    assert "답장을 받지 않는" in j.handle("거기에 알겠다고 답장해줘") and m.sent == []   # 70묶음: no-reply 주소에는 보내지 않음
    j.handle("엄마 메일 읽어줘")
    j.handle("거기에 알겠다고 답장해줘")
    assert m.sent[-1]["to"] == "mom@family.example" and m.sent[-1]["body"] == "알겠습니다."   # 전에는 본문이 '거기에 알겠다고'
    j.handle("김팀장 메일 읽어줘")
    j.handle("김팀장한테 늦는다고 답장해줘")
    assert m.sent[-1]["to"] == "kim@corp.example" and m.sent[-1]["body"] == "늦을 것 같습니다."   # 98묶음: 정결 님이 안 한 '조금'을 빼고
    n = len(m.sent)
    assert "무슨 내용" in j.handle("답장해줘") and len(m.sent) == n   # 빈 본문은 보내지 않음
    assert "엄마" in j.handle("엄마한테 온 거 있어?")
    assert asked   # 보내기는 늘 먼저 물음
    j.close()


def test_calendar_words(cfg):
    j = _j(cfg)
    now = datetime.now().replace(second=0, microsecond=0)
    cal = EditCal([ev("팀 회의", now + timedelta(hours=2), now + timedelta(hours=3)),
                   ev("치과", now + timedelta(days=1, hours=1), now + timedelta(days=1, hours=2))])
    j.registry.add(cal)
    assert "미용실" in j.handle("내일 3시에 미용실 넣어줘")
    assert rule_understand("팀 회의 취소해줘")["args"]["op"] == "delete"
    assert rule_understand("1번 예약 취소")["intent"] == "schedule"
    assert rule_understand("오늘 바빠?")["args"]["op"] == "list"
    out = j.handle("일정 다 보여줘")
    assert "팀 회의" in out and "치과" in out   # 오늘만이 아니라 이번 주
    j.close()


def test_timer_schedule_memory(cfg):
    j = _j(cfg)
    j.handle("5분 타이머")
    assert "5분 남음" in j.handle("타이머 얼마 남았어")
    j.handle("매일 밤 11시에 불 꺼줘")
    out = j.handle("예약된 거 뭐 있어")
    assert "1. 매일 23:00" in out and "불 꺼줘" in out
    assert "'내 생일은 ~야 기억해'" in j.handle("내 생일 언제야")
    j.close()


def test_routine_colon_not_split(cfg):
    assert not looks_multi("아침 루틴 만들어줘: 불 켜고 날씨 알려줘")
    j = _j(cfg)
    out = j.handle("아침 루틴 만들어줘: 불 켜고 날씨 알려줘")
    assert "2단계" in out and "날씨 알려줘" in out
    j.close()


def test_site_search_and_folders(cfg, tmp_path):
    j = _j(cfg)
    hand = Hand()
    j.registry.add(hand)
    out = j.handle("유튜브에서 고양이 영상 찾아줘")
    assert "유튜브에서 '고양이 영상' 검색 결과를 열었어요" in out
    assert hand.done[-1]["target"].startswith("https://www.youtube.com/results?search_query=")
    assert rule_understand("바탕화면에 뭐 있어")["args"]["folder"] == "desktop"
    assert rule_understand("최근 다운로드")["args"]["op"] == "recent_downloads"
    (tmp_path / "Desktop").mkdir()
    (tmp_path / "Desktop" / "보고서.txt").write_text("x", encoding="utf-8")
    j.thinker.home_dir = tmp_path
    assert "보고서.txt" in j.handle("바탕화면에 뭐 있어")
    j.close()
