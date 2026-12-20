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
