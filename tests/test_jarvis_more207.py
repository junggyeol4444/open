"""165묶음: 폴더 만들기 말 더 ('방송자료 폴더 만들어줘'는 곳을 안 말하면 바탕 화면에 만들고 그렇게 말함),
'집에 다 꺼'가 '집에'라는 프로그램을 닫으려 하던 것 (이제 집 기기 모두 끄기, 먼저 물음), 'C드라이브 정리'는 정리 화면만 엶."""
import pathlib

from jarvis.mind.understand import rule_understand as r


def test_mkdir_words():
    assert r("문서에 영수증 폴더 만들어줘")["args"]["name"] == "영수증"   # 전에는 '못 해요'
    a = r("방송자료 폴더 만들어줘")["args"]
    assert a["op"] == "mkdir" and a["where"] == "바탕화면" and a["default_where"]
    assert r("폴더 만들어 방송자료")["args"]["name"] == "방송자료"
    assert r("새 폴더 만들어")["intent"] == "notyet"   # 어디인지 물음
    assert r("바탕화면 폴더 용량")["args"] == {"op": "dirsize", "where": "바탕화면"}


def test_mkdir_says_where(cfg, tmp_path):
    from jarvis.app import Jarvis
    (tmp_path / "Desktop").mkdir()
    j = Jarvis(cfg, register_parts=False)
    j.thinker.home_dir = tmp_path
    out = j.handle("방송자료 폴더 만들어줘")
    assert (tmp_path / "Desktop" / "방송자료").is_dir() and "바탕 화면에 만들었어요" in out
    assert "이미 있어요" in j.handle("방송자료 폴더 만들어줘")
    assert "쓸 수 없어요" in j.handle("폴더 만들어 a/b")
    j.close()


def test_home_all_off_words():
    for p in ("집에 다 꺼", "집에 있는 거 다 꺼", "다 끄고 자자"):
        assert r(p)["args"] == {"op": "all_off"}, p   # 끄기 전에 늘 물음 (전에는 '집에' 프로그램 닫기·그냥 대화)


def test_disk_cleanup_opens_settings():
    a = r("c드라이브 정리해줘")["args"]
    assert a["op"] == "settings_page" and a["page"] == "storagesense"   # 화면만 엶, 지우지 않음
    assert r("c드라이브 용량")["args"] == {"op": "disk", "drive": "C"}


def test_food_timer_and_stopwatch(cfg, monkeypatch):
    assert r("컵라면 3분")["args"] == {"op": "add", "seconds": 180, "label": "컵라면"}   # 전에는 그냥 대화
    assert r("라면 3분 걸려?")["intent"] != "timer"
    from jarvis.app import Jarvis
    import jarvis.mind.thinker as th
    j = Jarvis(cfg, register_parts=False)
    assert "몇 분" in j.handle("라면 타이머")   # 전에는 '몇 시에 울릴지' 물었음
    assert "없어요" in j.handle("스톱워치 몇 분 됐어")
    clock = [1000.0]
    monkeypatch.setattr(th.time, "monotonic", lambda: clock[0])
    assert "시작" in j.handle("스톱워치 시작")
    clock[0] += 125
    assert "2분 5초" in j.handle("스톱워치 몇 분 됐어")
    clock[0] += 3600
    assert "1시간 2분 5초" in j.handle("스톱워치 멈춰")
    j.close()


def test_six_oclock_alarm_says_pm(cfg):
    from jarvis.app import Jarvis
    j = Jarvis(cfg, register_parts=False)
    out = j.handle("내일 6시 알람")
    assert "18:00" in out and "새벽 6시" in out   # 오후로 맞춘 것을 말함 (전에는 말이 없었음)
    assert "새벽" not in j.handle("내일 9시 알람")
    j.close()
