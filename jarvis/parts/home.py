"""스마트홈 부품: 여러 플랫폼의 기기를 한 목록으로 보고 켜고 끈다.

- Home Assistant : 주소 + 긴 수명 토큰 (REST API: /api/states, /api/services/<도메인>/<서비스>)
                   여기에 붙인 기기(Matter, 구글 홈에 붙은 기기 일부, 샤오미 등)는 모두 이 길로 다룸
- SmartThings    : 개인 토큰 (api.smartthings.com/v1). 2024-12-30 뒤 만든 개인 토큰은 24시간만 유효 (SmartThings 문서)
- 필립스 휴      : 브리지 주소 + 앱 키 (브리지 버튼 누르고 `jarvis 연결` 에서 받기, CLIP API v2)
- 투야/스마트 라이프 : tinytuya(MIT) 로 집 안에서 직접 (기기 ID·주소·로컬 키는 `python -m tinytuya wizard` 결과 devices.json)
- 구글 홈        : 구글이 PC 프로그램용 기기 조작 API 를 내지 않아서(Home API 는 안드로이드·iOS 용) Home Assistant 를 거쳐서 씀

도어락·가스·보일러·히터·차고문·경보 같은 기기는 늘 먼저 물어본다 (안전 장치).
"""

from __future__ import annotations

import json
import logging
import re
import ssl
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass

from jarvis.core.part import Kind, Needs, Part

log = logging.getLogger(__name__)

PROVIDERS = {
    "homeassistant": {"label": "Home Assistant", "help": "Home Assistant 주소(예: http://192.168.0.10:8123)와 프로필 > 보안 > '장기 액세스 토큰'을 넣으세요."},
    "smartthings": {"label": "SmartThings", "help": "account.smartthings.com/tokens 에서 기기 읽기·조작 권한으로 토큰을 만들어 넣으세요. 새로 만든 토큰은 24시간만 쓸 수 있어요."},
    "hue": {"label": "필립스 휴", "help": "브리지 IP 를 넣고, 브리지 가운데 버튼을 누른 뒤 30초 안에 Enter 를 누르세요."},
    "tuya": {"label": "투야 / 스마트 라이프", "help": "`python -m tinytuya wizard` 로 만든 devices.json 경로를 넣으세요 (투야 IoT 개발자 계정 필요, tinytuya 안내)."},
}

# 말로 부르는 기기 종류 -> 표준 종류
KIND_WORDS = {
    "light": ("불", "조명", "전등", "전구", "라이트", "램프", "스탠드", "무드등", "형광등"),
    "switch": ("플러그", "콘센트", "스위치", "멀티탭", "가습기", "제습기", "전기장판", "전기매트", "온수매트", "전기포트", "커피머신"),
    "fan": ("선풍기", "환풍기", "팬", "서큘레이터", "공기청정기"),
    "climate": ("에어컨", "에어콘", "냉방", "난방", "보일러", "히터", "온풍기", "라디에이터", "온도"),
    "cover": ("커튼", "블라인드", "셔터", "차고", "창문"),
    "media": ("티비", "tv", "텔레비전", "스피커"),
    "vacuum": ("청소기", "로봇청소기"),
    "lock": ("도어락", "현관", "잠금", "자물쇠"),
    "valve": ("가스", "밸브", "수도"),
}
RISKY_WORDS = re.compile(r"(도어락|현관|창문|잠금|자물쇠|가스|보일러|히터|난로|전기\s*장판|전기\s*매트|온수\s*매트|온풍기|라디에이터|전기\s*포트|전기레인지|인덕션|오븐|차고|대문|경보|금고|lock|garage|gas|heater|oven|alarm)", re.I)
RISKY_KINDS = {"lock", "alarm", "valve"}


@dataclass
class Device:
    backend: str
    id: str
    name: str
    kind: str
    state: str = ""
    extra: dict | None = None

    @property
    def risky(self) -> bool:
        return self.kind in RISKY_KINDS or bool(RISKY_WORDS.search(self.name)) or (self.extra or {}).get("risky", False)


def _req(url, method="GET", body=None, headers=None, insecure=False):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json", **(headers or {})})
    ctx = None
    if insecure:  # 휴 브리지는 집 안 기기라 인증서를 브라우저처럼 확인할 수 없음
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    with urllib.request.urlopen(req, timeout=15, context=ctx) as r:
        raw = r.read()
    return json.loads(raw) if raw else None


class UnsupportedStep(ValueError):
    """이 서비스·기기로는 못 하는 조작 (엉뚱하게 켜지 않고 못 한다고 말하기)."""


class _Backend:
    def __init__(self, acc: dict, store) -> None:
        self.acc, self.store = acc, store

    @property
    def name(self) -> str:
        return self.acc["id"]

    def secret(self) -> str:
        return self.store.get(f"home:{self.name}") or ""


class HomeAssistant(_Backend):
    DOMAIN_KIND = {"light": "light", "switch": "switch", "fan": "fan", "climate": "climate", "cover": "cover",
                   "media_player": "media", "vacuum": "vacuum", "lock": "lock", "alarm_control_panel": "alarm",
                   "input_boolean": "switch", "scene": "scene", "script": "script", "humidifier": "switch", "water_heater": "climate",
                   "valve": "valve"}

    def _h(self):
        return {"Authorization": f"Bearer {self.secret()}"}

    def devices(self) -> list[Device]:
        out = []
        for st in _req(self.acc["url"].rstrip("/") + "/api/states", headers=self._h()) or []:
            dom = st["entity_id"].split(".", 1)[0]
            if dom not in self.DOMAIN_KIND:
                continue
            attrs = st.get("attributes", {})
            risky = attrs.get("device_class") in ("garage", "gate", "door", "gas")
            extra = {"domain": dom, "risky": risky}
            if dom == "light" and attrs.get("brightness") is not None:   # HA light 밝기 0~255
                extra["brightness_pct"] = round(int(attrs["brightness"]) * 100 / 255)
            for k in ("temperature", "current_temperature"):   # 에어컨: 맞춘 온도, 지금 실내 온도 (HA climate 속성)
                if dom == "climate" and attrs.get(k) is not None:
                    extra[k] = attrs[k]
            out.append(Device(self.name, st["entity_id"], attrs.get("friendly_name", st["entity_id"]), self.DOMAIN_KIND[dom],
                              st.get("state", ""), extra))
        return out

    def act(self, dev: Device, action: str, value=None) -> str:
        dom = dev.extra["domain"]
        svc, data = None, {"entity_id": dev.id}
        if action in ("on", "off"):
            if dom == "lock":
                svc = "unlock" if action == "on" else "lock"
            elif dom == "cover":
                svc = "open_cover" if action == "on" else "close_cover"
            elif dom == "valve":   # valve.open_valve / close_valve (가스·수도 밸브)
                svc = "open_valve" if action == "on" else "close_valve"
            elif dom == "vacuum":   # vacuum 에는 켜기·끄기 대신 start / return_to_base
                svc = "start" if action == "on" else "return_to_base"
            elif dom in ("scene", "script"):
                svc = "turn_on"
            else:
                svc = f"turn_{action}"
        elif action == "brightness":
            dom, svc, data["brightness_pct"] = "light", "turn_on", int(value)
        elif action == "brightness_step":   # 지금 밝기에서 %만큼 (light.turn_on brightness_step_pct, -100~100)
            dom, svc, data["brightness_step_pct"] = "light", "turn_on", max(-100, min(100, int(value)))
        elif action == "temperature":
            dom, svc, data["temperature"] = "climate", "set_temperature", float(value)
        elif action in ("volume_up", "volume_down"):   # media_player.volume_up / volume_down
            dom, svc = "media_player", action
        elif action in ("speed_up", "speed_down"):   # fan.increase_speed / fan.decrease_speed (홈어시스턴트 fan 문서)
            if dom != "fan":
                raise UnsupportedStep("이 기기는 켜고 끄기만 되는 플러그라 바람 세기를 바꿀 수 없어요")
            dom, svc = "fan", "increase_speed" if action == "speed_up" else "decrease_speed"
        elif action == "fan_percent":   # fan.set_percentage, percentage 0~100 (홈어시스턴트 fan.set_percentage 문서)
            if dom != "fan":
                raise UnsupportedStep("이 기기는 켜고 끄기만 되는 플러그라 바람 세기를 바꿀 수 없어요")
            dom, svc, data["percentage"] = "fan", "set_percentage", max(1, min(100, int(value)))
        elif action == "oscillate":   # fan.oscillate, oscillating: true/false (홈어시스턴트 fan.oscillate 문서)
            if dom != "fan":
                raise UnsupportedStep("이 기기는 켜고 끄기만 되는 플러그라 회전을 바꿀 수 없어요")
            dom, svc, data["oscillating"] = "fan", "oscillate", bool(value)
        elif action == "hvac_mode":   # climate.set_hvac_mode: off, heat, cool, heat_cool, auto, dry, fan_only
            if str(value) not in ("off", "heat", "cool", "heat_cool", "auto", "dry", "fan_only"):
                raise UnsupportedStep(f"모르는 에어컨 모드: {value}")
            dom, svc, data["hvac_mode"] = "climate", "set_hvac_mode", str(value)
        elif action == "color":   # light.turn_on color_name (예: red, cornflowerblue)
            dom, svc, data["color_name"] = "light", "turn_on", str(value)
        elif action == "color_temp":   # light.turn_on color_temp_kelvin (낮을수록 따뜻함)
            dom, svc, data["color_temp_kelvin"] = "light", "turn_on", int(value)
        elif action == "temp_step":   # 지금 맞춘 온도(상태의 temperature 속성)에서 value 도
            st = _req(f"{self.acc['url'].rstrip('/')}/api/states/{dev.id}", headers=self._h()) or {}
            cur = (st.get("attributes") or {}).get("temperature")
            if cur is None:
                raise UnsupportedStep(f"{dev.name}: 지금 맞춘 온도를 알 수 없어요")
            dom, svc, data["temperature"] = "climate", "set_temperature", round(float(cur) + float(value), 1)
        else:
            raise UnsupportedStep(f"모르는 조작: {action}")
        _req(f"{self.acc['url'].rstrip('/')}/api/services/{dom}/{svc}", "POST", data, self._h())
        return f"{dev.name}: {svc}"


    def history(self, dev: Device, hours: int = 24) -> list[tuple[str, str]]:
        """상태가 바뀐 기록 [(상태, 바뀐 때 ISO)] 오래된 것부터.
        공식 REST API: GET /api/history/period/<시작 시각>?filter_entity_id=..&minimal_response&no_attributes"""
        from datetime import datetime, timedelta, timezone

        start = (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%S+00:00")
        q = urllib.parse.urlencode({"filter_entity_id": dev.id}) + "&minimal_response&no_attributes"
        url = f"{self.acc['url'].rstrip('/')}/api/history/period/{urllib.parse.quote(start)}?{q}"
        data = _req(url, headers=self._h()) or []
        rows = data[0] if data and isinstance(data[0], list) else []
        return [(str(r.get("state", "")), str(r.get("last_changed", ""))) for r in rows if isinstance(r, dict)]


class SmartThings(_Backend):
    BASE = "https://api.smartthings.com/v1"

    def _h(self):
        return {"Authorization": f"Bearer {self.secret()}"}

    def _base(self):
        return self.acc.get("url", self.BASE).rstrip("/")

    def devices(self) -> list[Device]:
        out = []
        data = _req(self._base() + "/devices", headers=self._h()) or {}
        for d in data.get("items", []):
            caps = {c.get("id") for comp in d.get("components", []) for c in comp.get("capabilities", [])}
            kind = ("lock" if "lock" in caps else "light" if "switchLevel" in caps or "colorControl" in caps
                    else "climate" if "thermostatCoolingSetpoint" in caps or "airConditionerMode" in caps
                    else "media" if "mediaPlayback" in caps or "tvChannel" in caps
                    else "vacuum" if "robotCleanerMovement" in caps else "switch" if "switch" in caps else "other")
            if kind == "other":
                continue
            out.append(Device(self.name, d["deviceId"], d.get("label") or d.get("name", d["deviceId"]), kind, "", {"caps": sorted(caps)}))
        return out

    def act(self, dev: Device, action: str, value=None) -> str:
        if action in ("on", "off"):
            if dev.kind == "lock":
                cmd = {"capability": "lock", "command": "unlock" if action == "on" else "lock", "arguments": []}
            else:
                cmd = {"capability": "switch", "command": action, "arguments": []}
        elif action == "brightness":
            cmd = {"capability": "switchLevel", "command": "setLevel", "arguments": [int(value)]}
        elif action == "temperature":
            cmd = {"capability": "thermostatCoolingSetpoint", "command": "setCoolingSetpoint", "arguments": [float(value)]}
        else:
            raise UnsupportedStep(f"모르는 조작: {action}")
        _req(f"{self._base()}/devices/{dev.id}/commands", "POST", {"commands": [{"component": "main", **cmd}]}, self._h())
        return f"{dev.name}: {cmd['command']}"


class Hue(_Backend):
    def _base(self):
        return self.acc.get("url") or f"https://{self.acc['bridge']}"

    def _h(self):
        return {"hue-application-key": self.secret()}

    def devices(self) -> list[Device]:
        out = []
        data = _req(self._base() + "/clip/v2/resource/device", headers=self._h(), insecure=True) or {}
        for d in data.get("data", []):
            for s in d.get("services", []):
                if s.get("rtype") == "light":
                    out.append(Device(self.name, s["rid"], d.get("metadata", {}).get("name", s["rid"]), "light"))
        return out

    def act(self, dev: Device, action: str, value=None) -> str:
        if action in ("on", "off"):
            body = {"on": {"on": action == "on"}}
        elif action == "brightness":
            body = {"on": {"on": True}, "dimming": {"brightness": float(value)}}
        else:
            raise ValueError("휴 전구는 켜기·끄기·밝기만 돼요")
        _req(f"{self._base()}/clip/v2/resource/light/{dev.id}", "PUT", body, self._h(), insecure=True)
        return f"{dev.name}: {action}"

    @staticmethod
    def pair(bridge: str, url: str = "") -> str:
        """브리지 버튼을 누른 뒤 부르면 앱 키를 받는다 (Hue 문서: POST /api, generateclientkey)."""
        r = _req((url or f"https://{bridge}") + "/api", "POST", {"devicetype": "jarvis#pc", "generateclientkey": True}, insecure=True)
        item = (r or [{}])[0]
        if "success" not in item:
            raise RuntimeError(f"브리지가 거절했어요: {item.get('error', {}).get('description', item)} (버튼을 누른 뒤 30초 안에 해 주세요)")
        return item["success"]["username"]


class Tuya(_Backend):
    def _devs(self) -> list[dict]:
        with open(self.acc["devices_json"], encoding="utf-8") as fh:
            return json.load(fh)

    def devices(self) -> list[Device]:
        out = []
        for d in self._devs():
            name = d.get("name") or d["id"]
            cat = d.get("category", "")
            kind = "light" if cat in ("dj", "dd", "xdd", "fwd") or "bulb" in name.lower() else "switch"
            out.append(Device(self.name, d["id"], name, kind, "", {"ip": d.get("ip", ""), "key": d.get("key", ""),
                                                                 "version": float(d.get("version") or 3.3)}))
        return out

    def act(self, dev: Device, action: str, value=None) -> str:
        import tinytuya

        x = dev.extra
        cls = tinytuya.BulbDevice if dev.kind == "light" else tinytuya.OutletDevice
        t = cls(dev.id, x["ip"] or "Auto", x["key"], version=x["version"])
        if action == "on":
            t.turn_on()
        elif action == "off":
            t.turn_off()
        elif action == "brightness" and dev.kind == "light":
            t.set_brightness_percentage(int(value))
        else:
            raise ValueError("투야 기기는 켜기·끄기(전구는 밝기)만 돼요")
        return f"{dev.name}: {action}"


BACKENDS = {"homeassistant": HomeAssistant, "smartthings": SmartThings, "hue": Hue, "tuya": Tuya}


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", s.lower())


_TYPE_WORDS = {   # 같은 종류(climate 등) 안에서도 서로 다른 기기
    "에어컨": ("에어컨", "에어콘", "aircon", "airconditioner"), "보일러": ("보일러", "boiler"), "히터": ("히터", "난로", "heater"),
    "가습기": ("가습기", "humidifier"), "제습기": ("제습기", "dehumidifier"), "공기청정기": ("공기청정기", "청정기", "purifier"),
    "선풍기": ("선풍기", "서큘레이터", "circulator", "fan"), "청소기": ("청소기", "vacuum"), "티비": ("티비", "tv", "텔레비전"),
    "스피커": ("스피커", "speaker"), "커튼": ("커튼", "curtain"), "블라인드": ("블라인드", "blind"), "가스": ("가스", "gas"),
    "전기장판": ("전기장판", "전기매트", "온수매트", "장판", "매트"), "전기포트": ("전기포트", "포트", "kettle"), "커피머신": ("커피머신", "커피", "coffee"),
    "온풍기": ("온풍기", "라디에이터", "radiator"),
}
_ROOMS = ("드레스룸", "아이방", "작은방", "큰방", "안방", "거실", "부엌", "주방", "화장실", "욕실", "현관", "침실", "서재", "베란다", "다용도실", "공부방", "옷방")


_ROOMS_EN = (("masterbedroom", ("안방",)), ("livingroom", ("거실",)), ("bedroom", ("안방", "침실")), ("kitchen", ("부엌",)),
              ("bathroom", ("화장실",)), ("restroom", ("화장실",)), ("toilet", ("화장실",)), ("entrance", ("현관",)), ("hallway", ("현관",)),
              ("frontdoor", ("현관",)), ("study", ("서재",)), ("office", ("서재",)), ("balcony", ("베란다",)), ("veranda", ("베란다",)),
              ("kidsroom", ("아이방", "작은방")), ("nursery", ("아이방",)), ("dressroom", ("드레스룸",)), ("laundry", ("다용도실",)), ("living", ("거실",)), ("lounge", ("거실",)))


def _rooms(s: str) -> set[str]:
    """이름 속 방 이름 ('작은방'을 '방'으로 보지 않게 긴 것부터). 영어 이름(Living Room Light)도 같은 방으로 봄."""
    out = set()
    low = s.lower().replace(" ", "")
    for en, ko in _ROOMS_EN:
        if en in low:
            out.update(ko)
            low = low.replace(en, " ")
    for r in _ROOMS:
        if r in s:
            out.add({"주방": "부엌", "욕실": "화장실"}.get(r, r))
            s = s.replace(r, " ")
    return out


# 플러그에 꽂은 기기처럼 종류(switch)가 같은 것이 많은 말: 이름에 그 말이 없으면 다른 기기를 대신 켜고 끄지 않음
_STRICT = {"가습기", "제습기", "전기장판", "전기포트", "커피머신", "온풍기"}


def match(devices: list[Device], said: str) -> list[Device]:
    """'거실 불', '에어컨', '침대 옆 스탠드' 같은 말과 맞는 기기들. 이름이 겹치면 가장 많이 겹치는 것들."""
    s = _norm(said)
    if not s:
        return []
    exact = [d for d in devices if _norm(d.name) == s]
    if exact:
        return exact
    if re.search(r"(^|\s)(꺼|켜|꺼줘|켜줘|끄고|켜고|꺼고|둬|놔둬|그대로|마|말고|말아|하지|끄지|켜지)(\s|$)", str(said)):
        return []   # 기기 이름에 시키는 말이 섞이면 짐작하지 않음 ('에어컨만 꺼 거실 불은 그대로 둬'가 거실 불을 껐음)
    if re.search(r"\d+\s*(분|시간|초)\s*(뒤|후|있다|지나)|(^|\s)(뒤에|후에|있다가|이따가?|나중에|반\s*시간)(\s|$)", str(said)):
        return []   # 때를 말한 말이 기기 이름에 남으면 (예약을 못 알아들은 것) 바로 하지 않음
    want_kind = next((k for k, ws in KIND_WORDS.items() if any(w in s for w in ws)), None)
    syn = [w for ws in _TYPE_WORDS.values() if any(w0 in s for w0 in ws) for w in ws]   # '선풍기' -> fan, circulator (영어 이름 'Fan Plug'도)
    scored = []
    for d in devices:
        n = _norm(d.name)
        score = 0.0
        if n and (n in s or s in n):
            score += 3
        # 이름 글자 2개씩 겹치는 정도
        grams = {n[i:i + 2] for i in range(len(n) - 1)}
        score += sum(1 for i in range(len(s) - 1) if s[i:i + 2] in grams) * 0.5
        if syn and any(w in n for w in syn):
            score += 3
        if want_kind and d.kind == want_kind:
            score += 1.5
        elif want_kind and d.kind != want_kind:
            score -= 2
        if score > 0.9:
            scored.append((score, d))
    if not scored:
        return []
    said_rooms = _rooms(s)
    if said_rooms:   # '화장실 불 켜': 다른 방 불(거실 불)을 켜지 않음 (전에는 '실' 한 글자가 겹쳐서 거실 불을 켰음). 방 이름 없는 기기는 그대로
        scored = [(sc, d) for sc, d in scored if not _rooms(_norm(d.name)) or (_rooms(_norm(d.name)) & said_rooms)]
        if not scored:
            return []
    strict = [ws for w0, ws in _TYPE_WORDS.items() if w0 in _STRICT and any(w in s for w in ws)]
    if strict:   # '전기장판 꺼': 이름에 장판·매트가 없는 '선풍기 플러그'를 끄지 않음 (전에는 종류가 같아서 껐음)
        scored = [(sc, d) for sc, d in scored if any(w in _norm(d.name) for ws in strict for w in ws)]
        if not scored:
            return []
    said_types = [ws for w0, ws in _TYPE_WORDS.items() if any(w in s for w in ws)]
    if said_types:   # '보일러 켜줘'가 에어컨을 켜지 않게: 이름에 다른 기기 종류 말이 있으면 뺌
        mine = set(w for ws in said_types for w in ws)
        others = set(w for ws in _TYPE_WORDS.values() for w in ws) - mine
        scored = [(sc, d) for sc, d in scored if any(w in _norm(d.name) for w in mine) or not any(w in _norm(d.name) for w in others)]
        if not scored:
            return []
    best = max(sc for sc, _ in scored)
    return [d for sc, d in scored if sc >= best - 0.01]


class HomeHub(Part):
    kind = Kind.HOME
    name = "home-hub"
    needs = Needs(30, 0)
    source = "Home Assistant REST API, SmartThings API, Philips Hue CLIP v2, tinytuya"
    license = "API 사용, tinytuya MIT"

    def __init__(self, config, accounts=None, store=None) -> None:
        super().__init__(config)
        from jarvis.connect.accounts import Accounts
        from jarvis.connect.secrets import SecretStore

        self.accounts = accounts or Accounts(config.data_dir)
        self.store = store or SecretStore(config.data_dir)

    def available(self) -> bool:
        return bool(self.accounts.list("home"))

    def backends(self):
        return [BACKENDS[a["provider"]](a, self.store) for a in self.accounts.list("home") if a.get("provider") in BACKENDS]

    def all_devices(self) -> tuple[list[Device], list[str]]:
        devs, errors = [], []
        for b in self.backends():
            try:
                devs += b.devices()
            except Exception as e:
                errors.append(f"{b.name}: {e}")
        return devs, errors

    def find(self, said: str) -> tuple[list[Device], list[str]]:
        devs, errors = self.all_devices()
        return match(devs, said), errors

    def _call(self, op: str = "devices", **kw):
        if op == "devices":
            devs, errors = self.all_devices()
            return {"items": [asdict(d) | {"risky": d.risky} for d in devs], "errors": errors}
        if op == "history":
            dev = kw["device"]
            if isinstance(dev, dict):
                dev = Device(**{k: v for k, v in dev.items() if k in Device.__dataclass_fields__})
            b = next(x for x in self.backends() if x.name == dev.backend)
            if not hasattr(b, "history"):
                raise NotImplementedError(f"{type(b).__name__} 는 지난 기록 보기를 아직 못 해요 (홈어시스턴트만)")
            return b.history(dev, int(kw.get("hours", 24)))
        if op == "act":
            dev = kw["device"]
            if isinstance(dev, dict):
                dev = Device(**{k: v for k, v in dev.items() if k in Device.__dataclass_fields__})
            b = next(x for x in self.backends() if x.name == dev.backend)
            return b.act(dev, kw["action"], kw.get("value"))
        raise ValueError(f"모르는 스마트홈 일: {op}")
