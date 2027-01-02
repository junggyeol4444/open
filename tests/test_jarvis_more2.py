"""할 일 목록, OBS 방송 조작(obs-websocket 5 규격대로 만든 가짜 서버), 뉴스, 선택한 글."""

import base64
import hashlib
import json
import threading

import pytest

from jarvis.app import Jarvis
from jarvis.core.part import Kind, Needs, Part


def test_todos_add_list_done_drop_keep_history(cfg):
    j = Jarvis(cfg, register_parts=False)
    assert "넣었어요: 장보기" in j.handle("할 일 추가해줘: 장보기")
    out = j.handle("내일까지 보고서 쓰기 할 일 추가해줘")
    assert "기한" in out
    out = j.handle("오늘 할 일 뭐야")
    assert out.startswith("남은 할 일 2개") and out.index("보고서") < out.index("장보기")  # 기한 있는 것 먼저
    assert "끝낸 걸로" in j.handle("1번 할 일 끝냈어")
    assert "남은 할 일 1개" in j.handle("할 일 보여줘")
    assert "뺐어요" in j.handle("1번 할 일 지워줘")
    assert "남은 할 일이 없어요" in j.handle("할 일 보여줘")
    assert "보고서" in j.handle("끝낸 할 일 보여줘")
    assert len(j.memory.db.execute("SELECT * FROM todos").fetchall()) == 2  # 지우지 않고 표시만
    j.close()


def test_briefing_includes_todos(cfg):
    j = Jarvis(cfg, register_parts=False)
    j.handle("할 일 추가해줘: 택배 보내기")
    assert "택배 보내기" in j.handle("오늘 어때?")
    j.close()


# --- OBS: protocol.md 대로 움직이는 가짜 obs-websocket 서버 ---------------------
class FakeObs:
    def __init__(self, password="secret"):
        self.password = password
        self.scene = "잡담"
        self.scenes = ["잡담", "게임 화면", "쉬는 시간"]
        self.streaming = self.recording = False
        self.muted = {"Mic/Aux": False, "Desktop Audio": False}
        self.vol_db = {"Mic/Aux": 0.0, "Desktop Audio": -6.0}
        self.replay = False   # 리플레이 버퍼가 켜져 있는지
        self.saved_replays = 0
        self.requests = []

    def handler(self, ws):
        salt, challenge = "c2FsdA==", "Y2hhbGxlbmdl"
        hello = {"obsStudioVersion": "30.0.0", "obsWebSocketVersion": "5.0.0", "rpcVersion": 1}
        if self.password:
            hello["authentication"] = {"challenge": challenge, "salt": salt}
        ws.send(json.dumps({"op": 0, "d": hello}))
        ident = json.loads(ws.recv())
        assert ident["op"] == 1 and ident["d"]["rpcVersion"] == 1
        if self.password:
            secret = base64.b64encode(hashlib.sha256((self.password + salt).encode()).digest()).decode()
            want = base64.b64encode(hashlib.sha256((secret + challenge).encode()).digest()).decode()
            if ident["d"].get("authentication") != want:
                ws.close(4009)  # AuthenticationFailed
                return
        ws.send(json.dumps({"op": 2, "d": {"negotiatedRpcVersion": 1}}))
        for raw in ws:
            m = json.loads(raw)
            d = m["d"]
            rt, data = d["requestType"], d.get("requestData") or {}
            self.requests.append(rt)
            ok, resp = True, {}
            if rt == "GetSceneList":
                resp = {"currentProgramSceneName": self.scene, "scenes": [{"sceneName": s, "sceneIndex": i} for i, s in enumerate(self.scenes)]}
            elif rt == "SetCurrentProgramScene":
                ok = data.get("sceneName") in self.scenes
                if ok:
                    self.scene = data["sceneName"]
            elif rt == "GetStreamStatus":
                resp = {"outputActive": self.streaming, "outputTimecode": "00:10:00.000", "outputReconnecting": False,
                        "outputDuration": 600000 if self.streaming else 0, "outputBytes": 450000000 if self.streaming else 0,
                        "outputSkippedFrames": 36 if self.streaming else 0, "outputTotalFrames": 36000 if self.streaming else 0}
            elif rt == "GetStats":
                resp = {"activeFps": 60.0, "renderSkippedFrames": 0, "renderTotalFrames": 36000, "cpuUsage": 12.0}
            elif rt == "GetRecordStatus":
                resp = {"outputActive": self.recording, "outputTimecode": "00:00:00.000"}
            elif rt == "StartStream":
                self.streaming = True
            elif rt == "StopStream":
                self.streaming = False
            elif rt == "StartRecord":
                self.recording = True
            elif rt == "StopRecord":
                self.recording = False
                resp = {"outputPath": "C:/Videos/2026-12-21.mkv"}
            elif rt == "GetInputList":
                resp = {"inputs": [{"inputName": n} for n in self.muted]}
            elif rt == "ToggleInputMute":
                self.muted[data["inputName"]] = not self.muted[data["inputName"]]
                resp = {"inputMuted": self.muted[data["inputName"]]}
            elif rt == "SetInputMute":
                self.muted[data["inputName"]] = bool(data["inputMuted"])
            elif rt == "GetInputVolume":
                db = self.vol_db[data["inputName"]]
                resp = {"inputVolumeDb": db, "inputVolumeMul": 10 ** (db / 20)}
            elif rt == "SetInputVolume":   # protocol.md: inputVolumeMul 0~20 또는 inputVolumeDb -100~26
                import math

                if "inputVolumeDb" in data:
                    ok = -100 <= data["inputVolumeDb"] <= 26
                    if ok:
                        self.vol_db[data["inputName"]] = float(data["inputVolumeDb"])
                else:
                    ok = 0 <= data["inputVolumeMul"] <= 20
                    if ok:
                        self.vol_db[data["inputName"]] = -100.0 if data["inputVolumeMul"] == 0 else 20 * math.log10(data["inputVolumeMul"])
            elif rt == "SaveReplayBuffer":
                ok = self.replay   # 꺼져 있으면 실패 (OutputNotRunning)
                if ok:
                    self.saved_replays += 1
            msg = {"op": 7, "d": {"requestType": rt, "requestId": d["requestId"],
                                  "requestStatus": {"result": ok, "code": 100 if ok else (501 if rt == "SaveReplayBuffer" else 600)}}}
            if resp:
                msg["d"]["responseData"] = resp
            ws.send(json.dumps(msg))


@pytest.fixture
def obs_server():
    ws_sync = pytest.importorskip("websockets.sync.server")
    pytest.importorskip("websocket")
    fake = FakeObs()
    srv = ws_sync.serve(fake.handler, "127.0.0.1", 0, subprotocols=["obswebsocket.json"])
    port = srv.socket.getsockname()[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield fake, f"ws://127.0.0.1:{port}"
    srv.shutdown()


def test_obs_control_through_chat(cfg, obs_server):
    from jarvis.connect.secrets import SecretStore
    from jarvis.parts.obs import ObsControl

    fake, url = obs_server
    cfg.connect.obs_url = url
    store = SecretStore(cfg.data_dir, use_keyring=False)
    store.set("obs:password", "secret")
    j = Jarvis(cfg, register_parts=False)
    j.registry.add(ObsControl(cfg, secrets=store))
    asked = []
    j.gate.ask = lambda d: asked.append(d) or True
    assert "장면 3개" in j.handle("장면 목록 보여줘")
    assert "게임 화면" in j.handle("게임 장면으로 바꿔줘") and fake.scene == "게임 화면"
    out = j.handle("방송 켜줘")
    assert asked and "시청자" in asked[-1] and fake.streaming and "시작했어요" in out
    assert "방송: 켜짐" in j.handle("OBS 상태 어때")
    assert "파일" in j.handle("녹화 시작해줘") or fake.recording
    assert "2026-12-21.mkv" in j.handle("녹화 멈춰")
    assert "껐어요" in j.handle("마이크 꺼줘") and fake.muted["Mic/Aux"]
    j.gate.ask = lambda d: False
    j.handle("방송 꺼줘")
    assert fake.streaming  # 아니오면 그대로
    j.close()


def test_obs_wrong_password_is_reported(cfg, obs_server):
    from jarvis.connect.secrets import SecretStore
    from jarvis.parts.obs import ObsControl

    fake, url = obs_server
    cfg.connect.obs_url = url
    store = SecretStore(cfg.data_dir, use_keyring=False)
    store.set("obs:password", "wrong")
    j = Jarvis(cfg, register_parts=False)
    j.registry.add(ObsControl(cfg, secrets=store))
    out = j.handle("OBS 상태 어때")
    assert "OBS 에 연결하지 못했어요" in out
    j.close()


def test_news_list_and_summary(cfg):
    from jarvis.parts.news import DdgsNews

    seen = []

    def search(q, k, tl):
        seen.append(q)
        return [{"title": "AI 새 모델 공개", "url": "https://news.example/1", "source": "예시일보", "body": "오늘 공개"},
                {"title": "AI 새 모델 공개", "url": "https://news.example/1b", "source": "중복", "body": ""},
                {"title": "반도체 수출 늘어", "url": "https://news.example/2", "source": "예시경제", "body": "12월"}]

    j = Jarvis(cfg, register_parts=False)
    j.registry.add(DdgsNews(cfg, search=search))
    out = j.handle("인공지능 뉴스 알려줘")
    assert seen[-1] == "인공지능 뉴스" and out.count("AI 새 모델 공개") == 1 and "https://news.example/2" in out
    cfg.connect.news_topics = ["인공지능"]
    assert "관심 뉴스" in j.handle("오늘 어때?")
    j.close()


class FakeKeys(Part):
    kind = Kind.ACT
    name = "fake-keys"
    needs = Needs(1, 0)

    def __init__(self):
        super().__init__(None)
        self.pressed = []

    def _call(self, op, key="", **kw):
        self.pressed.append((op, key))


class EchoLang(Part):
    kind = Kind.LANGUAGE
    name = "echo"
    needs = Needs(1, 0)

    def _call(self, mode, text="", context="", **kw):
        if mode == "understand":
            return {"intent": "chat", "goal": text, "topic": "", "args": {}, "feedback": 0}
        return "받은 글: " + context.split("[정결 님이 복사해 둔 글]\n", 1)[-1][:40]


def test_selected_text_copied_then_used(cfg):
    j = Jarvis(cfg, register_parts=False)
    keys = FakeKeys()
    j.registry.add(keys)
    j.registry.add(EchoLang(None))
    j.thinker.clipboard_reader = lambda: "선택한 문장입니다"
    out = j.handle("선택한 글 번역해줘")
    assert keys.pressed == [("hotkey", "ctrl+c")] and "선택한 문장입니다" in out
    j.close()


class FakeReader(Part):
    kind = Kind.READ
    name = "fake-reader"
    needs = Needs(1, 0)

    def _call(self, url):
        return {"title": "예시 기사", "text": "자비스가 새 기능을 얻었다. 날씨와 뉴스를 알려 준다.", "url": url}


class PageLang(Part):
    kind = Kind.LANGUAGE
    name = "page-lang"
    needs = Needs(1, 0)

    def _call(self, mode, text="", context="", **kw):
        if mode == "understand":
            return {"intent": "chat", "goal": text, "topic": "", "args": {}, "feedback": 0}
        return "요약: " + context.splitlines()[1][:20]


def test_summarize_current_browser_page(cfg):
    j = Jarvis(cfg, register_parts=False)
    keys = FakeKeys()
    j.registry.add(keys)
    j.registry.add(FakeReader(None))
    j.registry.add(PageLang(None))
    j.thinker.foreground_reader = lambda: {"process": "chrome.exe", "title": "예시 기사 - Chrome"}
    j.thinker.clipboard_reader = lambda: "https://news.example/a"
    out = j.handle("지금 보고 있는 페이지 요약해줘")
    assert [k for _, k in keys.pressed] == ["ctrl+l", "ctrl+c", "esc"]
    assert out.startswith("요약: 자비스가 새 기능") and "출처: https://news.example/a" in out
    j.thinker.foreground_reader = lambda: {"process": "notepad.exe", "title": "메모"}
    assert "브라우저가 아니에요" in j.handle("이 페이지 요약해줘")
    out = j.handle("https://news.example/b 요약해줘")
    assert out.startswith("요약:") and "https://news.example/b" in out
    j.close()
