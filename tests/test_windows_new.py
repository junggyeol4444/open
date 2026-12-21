"""윈도우에서 새 부품이 실제로 돌아가는지 확인 (GitHub Actions 윈도우 환경).

- ddgs 로 검색 서버 없이 실제 웹 검색
- trafilatura 로 실제 페이지 본문 뽑기
- playwright 브라우저로 내 PC 페이지 열기, 요소 번호 붙이기, 입력, 누르기, 결과 읽기
- sherpa-onnx 한국어 모델 받기, 한국어 음성 인식, 한국어 호출어 판단, Silero VAD 말소리 감지
"""

import sys
import threading
import urllib.request
import wave
from http.server import BaseHTTPRequestHandler, HTTPServer

import numpy as np
import pytest

from jarvis.config import Config

win = pytest.mark.skipif(sys.platform != "win32", reason="윈도우 전용")


@pytest.fixture
def wcfg(tmp_path):
    return Config(home=tmp_path / "home")


@win
def test_ddgs_real_search(wcfg):
    pytest.importorskip("ddgs")
    from jarvis.parts.web import DdgsSearch

    s = DdgsSearch(wcfg)
    assert s.available()
    res = s.call(query="파이썬 공식 문서", k=5)
    print("ddgs 검색 결과:", [r["title"] for r in res])
    from jarvis.app import Jarvis

    j = Jarvis(wcfg)
    res2 = j.thinker.search("파이썬")  # ddgs 가 막혀도 위키백과까지 내려가서 결과가 나와야 함
    print("자비스 검색 결과:", [r["title"] for r in res2])
    j.close()
    assert res2 and res2[0]["url"].startswith("http")


@win
def test_wikipedia_search_real(wcfg):
    from jarvis.parts.web import WikipediaSearch

    res = WikipediaSearch(wcfg).call(query="아이언맨", k=3)
    print("위키백과:", res)
    assert res and "wikipedia.org" in res[0]["url"]


@win
def test_trafilatura_reads_real_page(wcfg):
    pytest.importorskip("trafilatura")
    from jarvis.parts.web import WebReader

    page = WebReader(wcfg).call(url="https://www.python.org/")
    print("제목:", page["title"], "글자 수:", len(page["text"]))
    assert "Python" in page["title"] and len(page["text"]) > 200


_PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>자비스 시험</title></head><body>
<h1>검색 시험</h1>
<input id="q" placeholder="검색어">
<button onclick="document.getElementById('out').innerText='결과: '+document.getElementById('q').value">검색</button>
<p id="out"></p></body></html>"""


class _H(BaseHTTPRequestHandler):
    def do_GET(self):
        body = _PAGE.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture
def local_page():
    srv = HTTPServer(("127.0.0.1", 0), _H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/"
    srv.shutdown()


@win
def test_playwright_browser_real(wcfg, local_page):
    pytest.importorskip("playwright")
    from jarvis.parts.browser import PlaywrightBrowser

    wcfg.parts.browser_headless = True
    b = PlaywrightBrowser(wcfg)
    assert b.available()
    b.start()
    try:
        b.call(op="open", url=local_page)
        obs = b.call(op="observe")
        print("요소:", obs["elements"])
        box = next(e for e in obs["elements"] if e["tag"] == "input")
        btn = next(e for e in obs["elements"] if e["text"] == "검색")
        b.call(op="type", number=box["n"], text="자비스")
        b.call(op="click", number=btn["n"])
        text = b.call(op="read")["text"]
        print("페이지 글:", text)
        assert "결과: 자비스" in text
    finally:
        b.stop()


def _wav(path):
    with wave.open(str(path)) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
        return a, w.getframerate()


@win
def test_sherpa_korean_models_recognize_and_wake(wcfg, tmp_path):
    pytest.importorskip("sherpa_onnx")
    from jarvis.parts.sherpa import (KO_REPO, SherpaKoreanHear, SherpaKoreanWake, download_models, make_vad,
                                     models_ready)

    download_models(wcfg.data_dir)
    assert models_ready(wcfg.data_dir)
    wav = tmp_path / "1.wav"
    urllib.request.urlretrieve(KO_REPO + "test_wavs/1.wav", wav)  # 정답: 지하철에서 다리를 벌리고 앉지 마라.
    audio, sr = _wav(wav)
    assert sr == 16000

    hear = SherpaKoreanHear(wcfg)
    text = hear.call(audio=audio)
    print("인식:", text)
    assert "지하철" in text

    wcfg.parts.wake_words = ["지하철"]
    wake = SherpaKoreanWake(wcfg)
    assert wake.call(audio=audio) is True
    wcfg.parts.wake_words = ["자비스"]
    assert wake.call(audio=audio) is False

    vad = make_vad(wcfg.data_dir)
    speech = False
    silence = np.zeros(16000, dtype=np.float32)
    for k in range(0, len(silence), 512):
        vad.accept_waveform(silence[k:k + 512])
        speech = speech or vad.is_speech_detected()
    assert speech is False  # 조용할 때는 말소리 아님
    for k in range(0, len(audio), 512):
        vad.accept_waveform(audio[k:k + 512])
        speech = speech or vad.is_speech_detected()
    assert speech is True


@win
def test_doctor_lists_new_parts(wcfg):
    from jarvis.app import Jarvis

    j = Jarvis(wcfg)
    names = {d["name"] for d in j.doctor()}
    j.close()
    assert {"ddgs-search", "playwright-browser", "sherpa-korean-wake", "sherpa-korean-stt", "ollama-embed"} <= names


@win
def test_watcher_records_user_actions_on_notepad(wcfg):
    """정결 님 조작 보고 배우기: 메모장 메뉴 클릭과 입력(한글 포함)이 화면 요소 이름·실제 칸 값과 함께 기록되는지."""
    pytest.importorskip("pywinauto")
    pytest.importorskip("pynput")
    import time as _t

    from pywinauto import Application, keyboard

    from jarvis.mind.corpus import read
    from jarvis.mind.watch import UserWatcher

    w = UserWatcher(wcfg.data_dir, wcfg.parts.watch_exclude)
    assert w.start()
    app = Application(backend="uia").start("notepad.exe")
    try:
        _t.sleep(2)
        win = app.top_window()
        win.set_focus()
        edit = [c for c in win.descendants() if c.element_info.control_type in ("Document", "Edit")][0]
        edit.click_input()
        _t.sleep(0.5)
        keyboard.send_keys("hello 안녕", with_spaces=True, pause=0.05)
        _t.sleep(3.5)  # 입력이 끝나고 2초 뒤에 묶어서 기록
        items = [c for c in win.descendants(control_type="MenuItem") if c.window_text() in ("File", "파일", "파일(F)")]
        if items:
            items[0].click_input()
            _t.sleep(1)
            keyboard.send_keys("{ESC}")
        _t.sleep(1.5)
    finally:
        w.stop()
        app.kill()
    demos = list(read(wcfg.data_dir, "demo"))
    for d in demos:
        print("기록:", d["window"], d["action"])
    typed = [d for d in demos if d["action"].get("op") == "type"]
    assert typed and "안녕" in typed[-1]["action"]["text"] and "hello" in typed[-1]["action"]["text"]
    assert any(d["action"].get("op") == "click" for d in demos)


@win
def test_chat_window_opens_in_edge(wcfg):
    import subprocess
    import threading
    import time as _t

    from jarvis.app import Jarvis
    from jarvis.ui.server import ChatApp

    wcfg.parts.watch_user = False
    a = ChatApp(lambda ask, notify: Jarvis(wcfg, ask=ask, notify=notify))
    threading.Thread(target=a.serve, kwargs={"open_window": True}, daemon=True).start()
    try:
        _t.sleep(8)
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq msedge.exe"], capture_output=True, text=True).stdout
        print(out[:300])
        assert "msedge.exe" in out
        import urllib.request

        html = urllib.request.urlopen(a.url, timeout=10).read().decode("utf-8")
        assert "자비스" in html
    finally:
        a.server.shutdown()
        subprocess.run(["taskkill", "/IM", "msedge.exe", "/F"], capture_output=True)


@win
def test_autostart_file(wcfg, tmp_path, monkeypatch):
    from jarvis.ui import tray

    monkeypatch.setenv("APPDATA", str(tmp_path))
    print(tray.set_autostart(True))
    f = tray.startup_file()
    body = f.read_text(encoding="utf-16")
    print(body)
    assert f.exists() and "-m jarvis tray" in body and "pythonw" in body.lower()
    tray.set_autostart(False)
    assert not f.exists()


@win
def test_tray_mode_starts_chat_server(tmp_path):
    """jarvis tray 를 실제로 띄우면 알림 영역 아이콘과 채팅 서버가 켜지는지 (서버 응답으로 확인)."""
    pytest.importorskip("pystray")
    import subprocess
    import time as _t
    import urllib.request

    home = str(tmp_path / "home").replace("\\", "/")
    cfgf = tmp_path / "j.toml"
    cfgf.write_text(f'home = "{home}"\n[parts]\nui_port = 8799\nwatch_user = false\n', encoding="utf-8")
    p = subprocess.Popen([sys.executable, "-m", "jarvis", "tray", "--config", str(cfgf)])
    try:
        html = ""
        for _ in range(40):
            _t.sleep(0.5)
            try:
                html = urllib.request.urlopen("http://127.0.0.1:8799/", timeout=2).read().decode("utf-8")
                break
            except Exception:
                continue
        assert "자비스" in html
        assert p.poll() is None  # 아이콘이 떠 있는 동안 계속 돌아감
    finally:
        p.kill()


@win
def test_barge_in_with_real_vad(wcfg, tmp_path):
    """말 끊기: 시끄러운 잡음에는 안 끊기고, 메아리보다 큰 실제 사람 말에는 끊기는지 (Silero VAD)."""
    pytest.importorskip("sherpa_onnx")
    from jarvis.parts.audio import barge_in_decider
    from jarvis.parts.sherpa import KO_REPO, download_models, make_vad

    download_models(wcfg.data_dir)
    wav = tmp_path / "2.wav"
    urllib.request.urlretrieve(KO_REPO + "test_wavs/2.wav", wav)
    audio, _ = _wav(wav)
    audio = audio / (np.abs(audio).max() + 1e-9) * 0.8
    frames = [audio[i:i + 512] for i in range(0, len(audio) - 512, 512)]
    rng = np.random.default_rng(0)

    d = barge_in_decider(make_vad(wcfg.data_dir, min_silence=0.2), 0.06, warmup_frames=12, need_frames=9)
    for f in frames[:12]:
        d(f * 0.05)  # 재생 시작: 작은 메아리
    noise = [d((rng.standard_normal(512) * 0.4).astype(np.float32)) for _ in range(60)]
    assert not any(noise), "잡음에 끊김"
    d2 = barge_in_decider(make_vad(wcfg.data_dir, min_silence=0.2), 0.06, warmup_frames=12, need_frames=9)
    for f in frames[:12]:
        d2(f * 0.05)
    hits = [d2(f) for f in frames[12:]]
    assert any(hits), "사람 말에 안 끊김"


@win
def test_check_auto_measures_parts_and_gpu(tmp_path):
    """jarvis 점검(auto): 부품을 하나씩 켜서 실제 사용량을 재고, 자체 모델 학습 속도를 잰다."""
    import json as _json
    import subprocess

    home = str(tmp_path / "home").replace("\\", "/")
    cfgf = tmp_path / "j.toml"
    cfgf.write_text(f'home = "{home}"\n[parts]\nwhisper_model = "tiny"\n', encoding="utf-8")
    r = subprocess.run([sys.executable, "-m", "jarvis", "check", "auto", "--config", str(cfgf)],
                       capture_output=True, text=True, encoding="utf-8", timeout=900)
    print(r.stdout[-3000:], r.stderr[-2000:])
    assert r.returncode == 0
    rep = _json.loads((tmp_path / "home" / "check_report.json").read_text(encoding="utf-8"))
    assert rep.get("measured"), "부품 사용량을 못 잼"
    assert any(v["ram_mb"] > 50 for v in rep["measured"].values())
    assert rep.get("gpu", {}).get("results")
    assert (tmp_path / "home" / "measured.json").exists()


@win
def test_secrets_in_windows_credential_manager(tmp_path):
    """비밀번호·토큰이 윈도우 자격 증명 관리자에 들어가고, 파일에는 평문이 안 남는지."""
    pytest.importorskip("keyring")
    from jarvis.connect.secrets import SecretStore

    s = SecretStore(tmp_path)
    assert s.kr is not None and s.where == "윈도우 자격 증명 관리자"
    name = f"test:{tmp_path.name}"
    s.set(name, "앱비번 1234")
    try:
        import keyring

        assert keyring.get_password("jarvis", name) == "앱비번 1234"
        assert not (tmp_path / "connect" / "secrets.bin").exists()
        # 긴 토큰(자격 증명 관리자 한 칸보다 큼)은 DPAPI 암호화 파일로
        long = "t" * 6000
        s.set(name + ":long", long)
        assert s.get(name + ":long") == long
        raw = (tmp_path / "connect" / "secrets.bin").read_bytes()
        assert b"tttttttttt" not in raw
    finally:
        s.delete(name)
        s.delete(name + ":long")
    assert s.get(name) is None


@win
def test_foreground_and_screenlog_on_notepad(wcfg):
    """화면 뜻 이해 1단계: 앞에 뜬 창(프로그램·제목)을 실제로 읽고, 바뀌면 '화면 활동' 기억으로 남기는지."""
    pytest.importorskip("pywinauto")
    import time as _t

    from pywinauto import Application

    from jarvis.app import Jarvis
    from jarvis.core.foreground import foreground
    from jarvis.mind.screenlog import ScreenLog

    j = Jarvis(wcfg, register_parts=False)
    app = Application(backend="uia").start("notepad.exe")
    try:
        _t.sleep(2)
        app.top_window().set_focus()
        _t.sleep(1)
        fg = foreground()
        print("앞 창:", fg)
        assert fg["process"].lower() == "notepad.exe"
        assert fg["title"]
        sl = ScreenLog(j, describe_minutes=999)
        sl.last_describe = _t.time()
        import jarvis.core.activity as act
        act_idle = act.system_idle_seconds
        act.system_idle_seconds = lambda: 1.0  # CI 에는 사람이 없어서 쉬는 중으로 보임
        try:
            got = sl.tick()
        finally:
            act.system_idle_seconds = act_idle
        print("남김:", got)
        assert got and got.lower().startswith("notepad.exe")
        assert any("notepad" in e.context.lower() for e in j.memory.recent(5, kind="activity"))
    finally:
        app.kill()
        j.close()


@win
def test_overlay_window_on_windows():
    """화면 구석 표시: 따로 된 프로세스로 창이 뜨고, 항상 위·초점 안 뺏음·마우스 지나감 스타일이 붙는지."""
    import ctypes
    import time

    from jarvis.ui.overlay import Overlay, OverlayModel

    m = OverlayModel()
    ov = Overlay(m, click_through=True)
    assert ov.start(), ov.last_error
    m.alert("💰 시험 후원 1,000원")
    hwnd = 0
    for _ in range(50):
        time.sleep(0.2)
        hwnd = ctypes.windll.user32.FindWindowW(None, "jarvis-overlay")
        if hwnd and ctypes.windll.user32.IsWindowVisible(hwnd):
            break
    assert not ov.last_error, ov.last_error
    assert hwnd, "구석 창을 못 찾음"
    assert ctypes.windll.user32.IsWindowVisible(hwnd)
    ex = ctypes.windll.user32.GetWindowLongW(hwnd, -20)
    assert ex & 0x00000008, "항상 위 아님"          # WS_EX_TOPMOST
    assert ex & 0x08000000, "초점 안 뺏기 아님"      # WS_EX_NOACTIVATE
    assert ex & 0x00000020, "마우스 지나가기 아님"   # WS_EX_TRANSPARENT
    ov.show(False)
    time.sleep(1.5)
    assert not ctypes.windll.user32.IsWindowVisible(hwnd)
    ov.stop()
    assert ov.proc.poll() is not None, "구석 표시 프로세스가 안 꺼짐"


@win
def test_window_layout_real_window(tmp_path):
    """창 배치: 진짜 창(tkinter)을 찾아 자리를 저장하고, 옮긴 뒤 되돌리면 그 자리로 돌아오는지 (WINDOWPLACEMENT 크기 확인)."""
    import subprocess
    import time

    from jarvis.core import winlayout

    code = ("import tkinter as tk; r = tk.Tk(); r.title('jarvis-layout-test'); "
            "r.geometry('300x200+100+100'); r.after(30000, r.destroy); r.mainloop()")
    p = subprocess.Popen([sys.executable, "-c", code])
    try:
        be = winlayout.WinBackend()
        mine = []
        for _ in range(50):
            time.sleep(0.2)
            mine = [w for w in be.list() if w[2] == "jarvis-layout-test"]
            if mine:
                break
        assert mine, "시험 창을 못 찾음 (GetWindowPlacement 실패일 수 있음)"
        hwnd, exe, _, place = mine[0]
        assert exe.startswith("python")
        print("저장된 자리", place)
        winlayout.save(tmp_path, "시험", be)
        moved = list(place)
        moved[6:10] = [400, 300, 700, 500]
        assert be.place(hwnd, moved), "SetWindowPlacement 실패"
        time.sleep(0.5)
        now = [w for w in be.list() if w[0] == hwnd][0][3]
        assert now[6:10] == [400, 300, 700, 500], now
        moves, missing = winlayout.plan(tmp_path, "시험", be)
        mv = [m for m in moves if m[0] == hwnd]
        assert mv and be.place(hwnd, mv[0][1])
        time.sleep(0.5)
        assert [w for w in be.list() if w[0] == hwnd][0][3][6:10] == place[6:10]
    finally:
        p.kill()


@win
def test_top_processes_real():
    from jarvis.core.system import top_processes

    out = top_processes("both")
    print(out)
    assert "램 많이 쓰는 프로그램:" in out and "CPU 많이 쓰는 프로그램:" in out


@win
def test_screen_record_real_gdigrab(tmp_path):
    """imageio-ffmpeg 의 윈도우 ffmpeg 로 실제 화면을 2초 녹화 (gdigrab 이 들어 있는지, 어느 인코더가 되는지)."""
    import time

    pytest.importorskip("imageio_ffmpeg")
    from jarvis.mind.screenrec import ScreenRecorder

    said = []
    rec = ScreenRecorder()
    out = rec.start(tmp_path, 2, said.append)
    print(out)
    assert "시작했어요" in out, out
    for _ in range(100):
        if said:
            break
        time.sleep(0.2)
    print(said, rec.proc and rec.proc.args)
    files = list(tmp_path.glob("*.mp4"))
    assert files and files[0].stat().st_size > 0, said


@win
def test_shutdown_privilege_can_be_enabled():
    """절전 전에 켜는 SE_SHUTDOWN_NAME 권한: 상수 값(0x20, 0x8, 0x2)과 구조가 맞으면 켜짐 (절전은 하지 않음)."""
    from jarvis.core.system import enable_shutdown_privilege

    assert enable_shutdown_privilege()
