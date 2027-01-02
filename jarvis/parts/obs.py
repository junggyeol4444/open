"""OBS 방송 조작 (obs-websocket 5.x, OBS 28 이상에 들어 있음).

- 주소: 기본 ws://127.0.0.1:4455 (obs-websocket README: "running by default on port 4455")
- 인증: 서버 Hello 의 salt·challenge 로 base64(sha256(base64(sha256(비밀번호+salt)) + challenge)) (protocol.md)
- 메시지: Identify(op 1, rpcVersion 1) -> Identified(op 2), Request(op 6) -> RequestResponse(op 7)
- 쓰는 요청: GetSceneList, SetCurrentProgramScene, GetStreamStatus, StartStream, StopStream,
  GetRecordStatus, StartRecord, StopRecord, GetInputList, ToggleInputMute, SetInputMute, SaveReplayBuffer,
  GetSceneItemList·SetSceneItemEnabled (지금 장면의 소스 보이기·숨기기),
  GetInputVolume·SetInputVolume (inputVolumeDb -100~26, inputVolumeMul 0~20 — protocol.md. 여기서는 0 dB·100% 를 넘기지 않음)
- 방송 상태 ('방송 끊겨?'): GetStreamStatus 의 outputReconnecting·outputDuration·outputBytes·outputSkippedFrames·outputTotalFrames,
  GetStats 의 activeFps·renderSkippedFrames·renderTotalFrames (protocol.md 응답 칸). 읽기만 함
- 비밀번호는 SecretStore("obs:password") 에만 둔다.
웹소켓 라이브러리: websocket-client (Apache-2.0)
"""

from __future__ import annotations

import base64
import hashlib
import json
import uuid

from jarvis.core.part import Kind, Needs, Part


def auth_string(password: str, salt: str, challenge: str) -> str:
    secret = base64.b64encode(hashlib.sha256((password + salt).encode("utf-8")).digest()).decode()
    return base64.b64encode(hashlib.sha256((secret + challenge).encode("utf-8")).digest()).decode()


class ObsError(RuntimeError):
    pass


class ObsClient:
    def __init__(self, url: str, password: str = "", timeout: float = 5.0, connect=None) -> None:
        self.url, self.password, self.timeout = url, password, timeout
        self._connect = connect
        self.ws = None

    def open(self) -> None:
        if self._connect is not None:
            self.ws = self._connect(self.url)
        else:
            import websocket

            self.ws = websocket.create_connection(self.url, timeout=self.timeout, subprotocols=["obswebsocket.json"])
        hello = json.loads(self.ws.recv())
        if hello.get("op") != 0:
            raise ObsError("OBS 가 인사(Hello)를 안 보냈어요")
        d = {"rpcVersion": 1, "eventSubscriptions": 0}
        auth = hello["d"].get("authentication")
        if auth:
            if not self.password:
                raise ObsError("OBS 웹소켓에 비밀번호가 걸려 있어요. `jarvis 연결` > OBS 에서 비밀번호를 넣어 주세요.")
            d["authentication"] = auth_string(self.password, auth["salt"], auth["challenge"])
        self.ws.send(json.dumps({"op": 1, "d": d}))
        try:
            ok = json.loads(self.ws.recv())
        except Exception:
            raise ObsError("OBS 가 연결을 끊었어요. 비밀번호가 맞는지 확인해 주세요.")
        if ok.get("op") != 2:
            raise ObsError("OBS 인증 실패")

    def request(self, rtype: str, data: dict | None = None) -> dict:
        if self.ws is None:
            self.open()
        rid = uuid.uuid4().hex
        msg = {"op": 6, "d": {"requestType": rtype, "requestId": rid}}
        if data:
            msg["d"]["requestData"] = data
        self.ws.send(json.dumps(msg))
        for _ in range(50):  # 사이에 오는 이벤트는 건너뜀
            r = json.loads(self.ws.recv())
            if r.get("op") == 7 and r["d"].get("requestId") == rid:
                st = r["d"].get("requestStatus", {})
                if not st.get("result"):
                    raise ObsError(f"{rtype} 실패: {st.get('comment') or st.get('code')}")
                return r["d"].get("responseData") or {}
        raise ObsError(f"{rtype} 답이 없어요")

    def close(self) -> None:
        if self.ws is not None:
            try:
                self.ws.close()
            except Exception:
                pass
            self.ws = None


def scene_names(resp: dict) -> list[str]:
    return [s.get("sceneName") or s.get("name", "") for s in resp.get("scenes", []) if (s.get("sceneName") or s.get("name"))]


def pick(names: list[str], said: str) -> str | None:
    """'게임' -> '게임 화면' 처럼 말한 이름과 가장 잘 맞는 것 (대소문자·띄어쓰기 무시)."""
    k = said.replace(" ", "").lower()
    if not k:
        return None
    exact = [n for n in names if n.replace(" ", "").lower() == k]
    if exact:
        return exact[0]
    part = [n for n in names if k in n.replace(" ", "").lower() or n.replace(" ", "").lower() in k]
    return part[0] if len(part) == 1 else None


class ObsControl(Part):
    kind = Kind.STREAM
    name = "obs-websocket"
    needs = Needs(ram_mb=10, vram_mb=0)
    source = "https://github.com/obsproject/obs-websocket (OBS 28+ 기본 포함), websocket-client"
    license = "GPL-2.0 (OBS, 따로 실행하는 프로그램), Apache-2.0 (websocket-client)"

    def __init__(self, config, connect=None, secrets=None) -> None:
        super().__init__(config)
        self._connect = connect
        self._secrets = secrets

    def available(self) -> bool:
        import importlib.util

        return self._connect is not None or importlib.util.find_spec("websocket") is not None

    def _password(self) -> str:
        sec = self._secrets
        if sec is None:
            from jarvis.connect.secrets import SecretStore

            sec = SecretStore(self.config.data_dir)
        return sec.get("obs:password") or ""

    def client(self) -> ObsClient:
        return ObsClient(self.config.connect.obs_url, self._password(), connect=self._connect)

    def _call(self, op: str = "status", name: str = "", input: str = "", want: str = "", percent=None, step_db=None) -> dict:
        c = self.client()
        try:
            if op == "status":
                st = c.request("GetStreamStatus")
                rc = c.request("GetRecordStatus")
                sc = c.request("GetSceneList")
                return {"streaming": bool(st.get("outputActive")), "stream_time": st.get("outputTimecode", ""),
                        "recording": bool(rc.get("outputActive")), "record_time": rc.get("outputTimecode", ""),
                        "scene": sc.get("currentProgramSceneName") or "", "scenes": scene_names(sc)}
            if op == "health":   # '방송 끊겨?', '비트레이트 얼마': GetStreamStatus·GetStats 값만 읽음 (protocol.md 의 응답 칸 이름 그대로)
                st = c.request("GetStreamStatus")
                try:
                    gs = c.request("GetStats")
                except Exception:
                    gs = {}
                return {"streaming": bool(st.get("outputActive")), "reconnecting": bool(st.get("outputReconnecting")),
                        "stream_time": st.get("outputTimecode", ""), "duration_ms": st.get("outputDuration") or 0,
                        "bytes": st.get("outputBytes") or 0, "skipped": st.get("outputSkippedFrames") or 0,
                        "total": st.get("outputTotalFrames") or 0, "fps": gs.get("activeFps"),
                        "render_skipped": gs.get("renderSkippedFrames") or 0, "render_total": gs.get("renderTotalFrames") or 0}
            if op == "live":   # 방송·녹화 중인지만 (자주 물어볼 때 가볍게)
                st = c.request("GetStreamStatus")
                rc = c.request("GetRecordStatus")
                return {"streaming": bool(st.get("outputActive")), "stream_time": st.get("outputTimecode", ""),
                        "recording": bool(rc.get("outputActive")), "record_time": rc.get("outputTimecode", "")}
            if op == "mics":   # 마이크처럼 보이는 입력과 음소거 여부 (방송 준비 확인용)
                names = [i.get("inputName", "") for i in c.request("GetInputList").get("inputs", [])]
                mics = [n for n in names if any(k in n.lower() for k in ("mic", "마이크", "aux"))]
                return {"mics": [(n, bool(c.request("GetInputMute", {"inputName": n}).get("inputMuted"))) for n in mics]}
            if op == "record_dir":
                return {"dir": c.request("GetRecordDirectory").get("recordDirectory", "")}
            if op == "scenes":
                sc = c.request("GetSceneList")
                return {"scene": sc.get("currentProgramSceneName") or "", "scenes": scene_names(sc)}
            if op == "scene":
                sc = c.request("GetSceneList")
                names = scene_names(sc)
                got = pick(names, name)
                if got is None:
                    return {"error": f"'{name}' 장면을 못 찾았어요. 장면: {', '.join(names)}"}
                c.request("SetCurrentProgramScene", {"sceneName": got})
                return {"scene": got}
            if op in ("start_stream", "stop_stream", "start_record", "stop_record"):
                rtype = {"start_stream": "StartStream", "stop_stream": "StopStream",
                         "start_record": "StartRecord", "stop_record": "StopRecord"}[op]
                return {"done": op, **c.request(rtype)}
            if op in ("mute", "volume"):
                inputs = [i.get("inputName", "") for i in c.request("GetInputList").get("inputs", [])]
                alias = {"마이크": ["mic", "마이크", "Mic/Aux"], "데스크톱 오디오": ["desktop", "데스크톱"], "게임 소리": ["game", "게임"],
                         "브금": ["bgm", "브금", "music", "음악"]}
                keys = alias.get(input.replace("  ", " "), [input])
                got = next((n for n in inputs for k in keys if k.lower() in n.lower()), None)
                if got is None:
                    return {"error": f"'{input}' 소리를 못 찾았어요. 소리: {', '.join(inputs)}"}
                if op == "volume":   # '마이크 볼륨 줄여': 그 소리만 (전에는 컴퓨터 전체 소리를 줄였음)
                    if percent is not None:
                        mul = max(0.0, min(1.0, float(percent) / 100))
                        c.request("SetInputVolume", {"inputName": got, "inputVolumeMul": mul})
                        return {"input": got, "percent": round(mul * 100)}
                    cur = float(c.request("GetInputVolume", {"inputName": got}).get("inputVolumeDb", 0.0))
                    new = max(-100.0, min(0.0, cur + float(step_db or 0)))
                    c.request("SetInputVolume", {"inputName": got, "inputVolumeDb": new})
                    return {"input": got, "db": round(new, 1), "was": round(cur, 1)}
                if want in ("on", "off"):   # SetInputMute: 켜기·끄기를 정해서 (obs-websocket 5 요청)
                    c.request("SetInputMute", {"inputName": got, "inputMuted": want == "off"})
                    return {"input": got, "muted": want == "off"}
                r = c.request("ToggleInputMute", {"inputName": got})
                return {"input": got, "muted": bool(r.get("inputMuted"))}
            if op == "source":   # GetSceneItemList·SetSceneItemEnabled (obs-websocket 5 protocol.md): 지금 장면의 소스 하나만
                scene = c.request("GetSceneList").get("currentProgramSceneName") or ""
                items = c.request("GetSceneItemList", {"sceneName": scene}).get("sceneItems", [])
                keys = {"캠": ["cam", "캠", "webcam", "카메라", "camera", "video capture", "비디오 캡처"]}.get(name, [name])
                got = [it for it in items for k in keys if k.lower() in str(it.get("sourceName", "")).lower()]
                got = list({id(x): x for x in got}.values())
                if not got:
                    return {"error": f"'{scene}' 장면에서 '{name}' 소스를 못 찾았어요. 소스: {', '.join(str(i.get('sourceName', '')) for i in items) or '없음'}"}
                if len(got) > 1:
                    return {"error": f"'{name}'에 맞는 소스가 {len(got)}개예요: {', '.join(str(i.get('sourceName', '')) for i in got)}. 이름을 정확히 말씀해 주세요."}
                it = got[0]
                c.request("SetSceneItemEnabled", {"sceneName": scene, "sceneItemId": it.get("sceneItemId"), "sceneItemEnabled": want == "on"})
                return {"scene": scene, "source": it.get("sourceName", ""), "enabled": want == "on"}
            if op == "save_replay":   # SaveReplayBuffer: OBS 에서 리플레이 버퍼가 켜져 있어야 함
                c.request("SaveReplayBuffer")
                return {"done": "save_replay"}
            return {"error": f"모르는 OBS 일: {op}"}
        finally:
            c.close()
