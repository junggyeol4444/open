"""프로그램이 켜지면 루틴, 인터넷 상태, 컴퓨터 끄기 예약."""

import subprocess
import time

from jarvis.app import Jarvis


def test_trigger_watch_runs_on_start_only(cfg):
    from jarvis.mind import routine as rt

    running = [set()]
    ran = []
    rt.add_trigger(cfg.data_dir, "obs64.exe", "방송 시작")
    w = rt.TriggerWatch(cfg.data_dir, ran.append, names=lambda: running[0])
    assert w.tick() == []                    # 처음엔 지금 상태만
    running[0] = {"obs64.exe", "explorer.exe"}
    assert w.tick() == ["방송 시작"] and ran == ["방송 시작"]
    assert w.tick() == []                    # 계속 켜져 있으면 또 안 함
    running[0] = {"explorer.exe"}
    w.tick()
    running[0] = {"obs64.exe"}
    assert w.tick() == ["방송 시작"]          # 껐다 켜면 다시


def test_trigger_commands(cfg):
    j = Jarvis(cfg, register_parts=False)
    assert "아직 없어요" in j.handle("OBS 켜지면 방송 시작 루틴 해줘")
    j.handle("방송 시작 루틴 만들어줘: 구석 표시 켜줘, 25분 집중")
    out = j.handle("OBS 켜지면 방송 시작 루틴 해줘")
    assert "obs64.exe 가 켜지면 '방송 시작' 루틴" in out
    assert "obs64.exe 켜지면 → 방송 시작" in j.handle("자동 루틴 목록 보여줘")
    assert "안 해요" in j.handle("OBS 켜지면 방송 시작 루틴 하지 마")
    assert "몰라요" in j.handle("이상한프로그램 켜지면 방송 시작 루틴 해줘")
    j.close()


def test_internet_check(cfg):
    from jarvis.core import netcheck

    def conn(host):
        if host == "www.youtube.com":
            raise OSError("timeout")
        return 5.0, 30.0 if host != "chzzk.naver.com" else 350.0

    r = netcheck.check(tries=2, connect=conn)
    t = netcheck.text(r)
    assert "일부가 느리거나 끊겨요 (치지직, 유튜브)" in t and "네이버: 30ms" in t and "유튜브: 연결 안 됨" in t
    j = Jarvis(cfg, register_parts=False)
    j.thinker.net_connect = lambda host: (1.0, 20.0)
    assert "괜찮아 보여요" in j.handle("인터넷 괜찮아?")
    j.close()


def test_shutdown_asks_and_cancels(cfg):
    calls = []
    run = lambda cmd, **kw: calls.append(cmd) or subprocess.CompletedProcess(cmd, 0, "", "")
    j = Jarvis(cfg, register_parts=False, ask=lambda q: False)
    j.thinker.shutdown_run = run
    assert "예약하지 않았어요" in j.handle("1시간 뒤 컴퓨터 꺼줘") and calls == []
    j.close()
    asked = []
    j = Jarvis(cfg, register_parts=False, ask=lambda q: asked.append(q) or True)
    j.thinker.shutdown_run = run
    out = j.handle("30분 뒤에 PC 재시작해줘")
    assert "컴퓨터 다시 시작을 예약했어요" in out
    assert calls[-1] == ["shutdown", "/r", "/t", "1800"] and "잃을 수 있어요" in asked[0]
    assert "취소했어요" in j.handle("컴퓨터 끄기 취소") and calls[-1] == ["shutdown", "/a"]
    j.close()
