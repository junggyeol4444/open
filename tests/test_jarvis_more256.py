"""214묶음: '웹캠 꺼'·'캠 켜줘'·'obs 소스 숨겨 웹캠'은 OBS 지금 장면의 캠 소스를 숨기거나 보이게 함
(obs-websocket 5 protocol.md 의 GetSceneItemList·SetSceneItemEnabled, 전에는 못 한다고만 했음).
보이게 하기는 시청자에게 바로 보여서 늘 먼저 물음. 'obs 장면 게임으로', '지금 장면 뭐야' (전에는 대화)."""
from jarvis.app import Jarvis
from jarvis.mind.understand import rule_understand as r


class FakeClient:
    def __init__(self, items):
        self.items = items
        self.sent = []

    def request(self, rt, data=None):
        self.sent.append((rt, data))
        if rt == "GetSceneList":
            return {"currentProgramSceneName": "게임", "scenes": [{"sceneName": "게임"}]}
        if rt == "GetSceneItemList":
            return {"sceneItems": self.items}
        return {}

    def close(self):
        pass


def test_words():
    assert r("웹캠 꺼")["args"] == {"op": "source", "name": "캠", "want": "off"}
    assert r("캠 켜줘")["args"]["want"] == "on"
    assert r("obs 소스 숨겨 웹캠")["args"]["name"] == "캠"
    assert r("obs 장면 게임으로")["args"] == {"op": "scene", "name": "게임"}
    assert r("지금 장면 뭐야")["args"] == {"op": "scenes"}


def _j(cfg, items, answer):
    from jarvis.parts.obs import ObsControl

    j = Jarvis(cfg, register_parts=False)
    obs = ObsControl(cfg, connect=lambda *a, **k: None)
    fc = FakeClient(items)
    obs.client = lambda: fc
    j.registry.add(obs)
    asked = []
    j.gate.ask = lambda d: asked.append(d) or answer
    return j, fc, asked


def test_hide_cam(cfg):
    j, fc, asked = _j(cfg, [{"sourceName": "Webcam", "sceneItemId": 3, "sceneItemEnabled": True},
                             {"sourceName": "채팅", "sceneItemId": 4, "sceneItemEnabled": True}], True)
    out = j.handle("웹캠 꺼")
    assert "숨겼어요" in out, out
    assert ("SetSceneItemEnabled", {"sceneName": "게임", "sceneItemId": 3, "sceneItemEnabled": False}) in fc.sent
    j.close()


def test_show_cam_asks_and_no_means_no(cfg):
    j, fc, asked = _j(cfg, [{"sourceName": "Webcam", "sceneItemId": 3, "sceneItemEnabled": False}], False)
    j.handle("캠 켜줘")
    assert asked and "시청자" in asked[-1]
    assert not any(rt == "SetSceneItemEnabled" for rt, _ in fc.sent)
    j.close()


def test_missing_source(cfg):
    j, fc, asked = _j(cfg, [{"sourceName": "채팅", "sceneItemId": 4}], True)
    assert "못 찾았어요" in j.handle("웹캠 꺼")
    j.close()
