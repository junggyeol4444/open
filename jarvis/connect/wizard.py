"""`jarvis 연결` (연결.bat): 메일·일정·스마트홈·텔레그램 계정 추가와 시험.

비밀번호는 화면에 안 보이게 받고(getpass), 윈도우 자격 증명 관리자(또는 DPAPI 암호화 파일)에만 저장한다.
채팅 창에서는 비밀번호를 받지 않는다 (대화 기록에 남지 않게).
"""

from __future__ import annotations

import getpass
from pathlib import Path

from jarvis.connect.accounts import Accounts
from jarvis.connect.secrets import SecretStore

MS_APP_HELP = """Outlook(마이크로소프트)은 비밀번호로는 연결이 안 되고(2024-09-16부터), 앱 등록 ID 가 필요해요.
 1) portal.azure.com 에 로그인 > 'Microsoft Entra ID' > '앱 등록' > '새 등록'
 2) 지원되는 계정 유형: '모든 조직 디렉터리의 계정 및 개인 Microsoft 계정'
 3) 등록 뒤 '인증' 메뉴에서 '공용 클라이언트 흐름 허용'을 '예'로
 4) '개요'의 '애플리케이션(클라이언트) ID'를 복사해서 아래에 붙여 넣기
 주의: 2024-06 부터 새 앱은 '디렉터리' 안에만 만들 수 있어서, 개인 계정이면 Azure 가입이 먼저 필요해요
       (가입할 때 카드 확인을 요구했다는 사용자 보고가 있어요)."""

GOOGLE_HELP = """구글 캘린더에 일정을 '추가'까지 하려면 구글 로그인이 필요해요 (보기만이면 '비공개 iCal 주소'가 더 쉬워요).
 1) console.cloud.google.com 에서 프로젝트를 만들고 'Google Calendar API' 사용 설정
 2) 'OAuth 동의 화면' 설정 (외부, 테스트 사용자에 내 구글 계정 추가)
 3) '클라이언트' > 만들기 > 유형 '데스크톱 앱' > JSON 다운로드
 4) 그 JSON 파일 경로를 아래에 넣기 (브라우저가 열리면 로그인)"""


def _ask(q: str, default: str = "") -> str:
    v = input(f"{q}{f' [{default}]' if default else ''}: ").strip()
    return v or default


def _pick(title: str, options: dict) -> str | None:
    keys = list(options)
    print(f"\n{title}")
    for i, k in enumerate(keys, 1):
        print(f"  {i}. {options[k]['label']}")
    print("  0. 돌아가기")
    v = input("번호: ").strip()
    if not v.isdigit() or not (1 <= int(v) <= len(keys)):
        return None
    return keys[int(v) - 1]


class Wizard:
    def __init__(self, cfg) -> None:
        self.cfg = cfg
        self.acc = Accounts(cfg.data_dir)
        self.store = SecretStore(cfg.data_dir)

    # --- 메일 -----------------------------------------------------------------
    def add_mail(self) -> None:
        from jarvis.parts.mail import PROVIDERS, Mailbox

        p = _pick("어떤 메일인가요?", PROVIDERS)
        if not p:
            return
        info = PROVIDERS[p]
        if info["help"]:
            print("\n" + info["help"])
        a = {"provider": p, "address": _ask("메일 주소")}
        if p == "custom":
            a["imap_host"] = _ask("IMAP 서버 (예: imap.example.com)")
            a["imap_port"] = int(_ask("IMAP 포트", "993"))
            a["smtp_host"] = _ask("SMTP 서버 (예: smtp.example.com)")
            a["smtp_port"] = int(_ask("SMTP 포트", "587"))
            a["smtp_mode"] = "ssl" if a["smtp_port"] == 465 else "starttls"
            ca = _ask("서버 인증서 파일 (집 서버처럼 직접 만든 인증서일 때만, 아니면 Enter)")
            if ca:
                a["cafile"] = ca
        if p in ("naver", "icloud", "custom"):
            a["username"] = _ask("로그인 아이디", a["address"])
        if info["auth"] == "microsoft":
            print("\n" + MS_APP_HELP)
            a["client_id"] = _ask("애플리케이션(클라이언트) ID")
            if not a["client_id"]:
                return
        a = self.acc.add("mail", a)
        try:
            if info["auth"] == "microsoft":
                from jarvis.connect import oauth

                ms = oauth.MicrosoftAuth(self.store, a["id"], a["client_id"])
                ms.login(oauth.MS_IMAP + oauth.MS_SMTP)  # 같은 outlook.office.com 권한이라 한 번에
            else:
                self.store.set(f"mail:{a['id']}", getpass.getpass("비밀번호(앱 비밀번호) - 화면에 안 보여요: ").replace(" ", ""))
            print(Mailbox(a, self.store).test())
        except Exception as e:
            print(f"연결 시험 실패: {e}\n설정은 저장해 두었어요. 고친 뒤 '7. 연결 시험'으로 다시 해 보세요.")

    # --- 일정 -----------------------------------------------------------------
    def add_calendar(self) -> None:
        from jarvis.parts.calendar import PROVIDERS, backend_for

        p = _pick("어떤 캘린더인가요?", PROVIDERS)
        if not p:
            return
        info = PROVIDERS[p]
        print("\n" + (GOOGLE_HELP if p == "google" else MS_APP_HELP if p == "outlook" else info["help"]))
        a = {"provider": p, "type": info["type"]}
        secret = None
        if info["type"] == "caldav":
            a["url"] = _ask("CalDAV 주소", info["url"])
            a["username"] = _ask("아이디")
            secret = getpass.getpass("비밀번호(앱 비밀번호) - 화면에 안 보여요: ").replace(" ", "") if p != "caldav" else getpass.getpass("비밀번호: ")
        elif info["type"] == "ics":
            secret = _ask("iCal(.ics) 주소")
        elif info["type"] == "google":
            path = _ask("다운로드한 OAuth 클라이언트 JSON 경로")
            if not path:
                return
        elif info["type"] == "microsoft":
            mails = [m for m in self.acc.list("mail") if m.get("client_id")]
            a["client_id"] = _ask("애플리케이션(클라이언트) ID", mails[0]["client_id"] if mails else "")
        a = self.acc.add("calendar", a)
        try:
            if secret is not None:
                self.store.set(f"calendar:{a['id']}", secret)
            if info["type"] == "google":
                from jarvis.connect.oauth import GOOGLE_CALENDAR, GoogleAuth

                GoogleAuth(self.store, a["id"]).login(Path(path).read_text(encoding="utf-8"), GOOGLE_CALENDAR)
            if info["type"] == "microsoft":
                from jarvis.connect.oauth import MS_CALENDAR, MicrosoftAuth

                MicrosoftAuth(self.store, a["id"], a["client_id"]).login(MS_CALENDAR)
            from datetime import datetime, timedelta

            n = len(backend_for(a, self.store).events(datetime.now().astimezone(), datetime.now().astimezone() + timedelta(days=7)))
            print(f"연결 성공: 앞으로 7일 일정 {n}개를 읽었어요.")
        except Exception as e:
            print(f"연결 시험 실패: {e}\n설정은 저장해 두었어요.")

    # --- 스마트홈 ---------------------------------------------------------------
    def add_home(self) -> None:
        from jarvis.parts.home import BACKENDS, PROVIDERS, Hue

        p = _pick("어떤 스마트홈인가요? (구글 홈 기기는 Home Assistant 를 거쳐서 연결해요)", PROVIDERS)
        if not p:
            return
        print("\n" + PROVIDERS[p]["help"])
        a = {"provider": p}
        secret = None
        if p == "homeassistant":
            a["url"] = _ask("주소", "http://homeassistant.local:8123")
            secret = getpass.getpass("장기 액세스 토큰 - 화면에 안 보여요: ")
        elif p == "smartthings":
            secret = getpass.getpass("개인 토큰 - 화면에 안 보여요: ")
        elif p == "hue":
            a["bridge"] = _ask("브리지 IP (예: 192.168.0.20)")
            input("브리지 가운데 버튼을 누르고 30초 안에 Enter 를 누르세요...")
            try:
                secret = Hue.pair(a["bridge"])
            except Exception as e:
                print(f"앱 키를 못 받았어요: {e}")
                return
        elif p == "tuya":
            a["devices_json"] = _ask("devices.json 경로")
        a = self.acc.add("home", a)
        if secret:
            self.store.set(f"home:{a['id']}", secret)
        try:
            devs = BACKENDS[p](a, self.store).devices()
            print(f"연결 성공: 기기 {len(devs)}개 - " + ", ".join(d.name for d in devs[:10]))
        except Exception as e:
            print(f"연결 시험 실패: {e}\n설정은 저장해 두었어요.")

    # --- 텔레그램 ---------------------------------------------------------------
    def add_telegram(self) -> None:
        from jarvis.remote.telegram import TelegramBridge

        print("\n텔레그램에서 @BotFather 에게 /newbot 을 보내 봇을 만들고, 받은 토큰을 넣으세요.")
        tok = getpass.getpass("봇 토큰 - 화면에 안 보여요: ").strip()
        if not tok:
            return
        self.store.set("telegram:token", tok)
        code = TelegramBridge.new_pair_code(self.acc)
        print(f"\n휴대폰 텔레그램에서 만든 봇에게 이렇게 보내세요:  /start {code}")
        print("자비스(채팅 창이나 알림 영역)가 켜져 있으면 연결되고, 그 뒤로 그 대화방에서만 자비스와 대화할 수 있어요.")

    # --- OBS ------------------------------------------------------------------
    def add_obs(self) -> None:
        print("\nOBS 에서 도구 > WebSocket 서버 설정 > 'WebSocket 서버 사용'을 켜고, '연결 정보 보기'의 서버 비밀번호를 넣으세요.")
        print("(기본 주소 ws://127.0.0.1:4455. 다른 PC 의 OBS 면 설정 jarvis.toml 의 [connect] obs_url 을 바꾸세요.)")
        pw = getpass.getpass("OBS WebSocket 비밀번호 (인증을 껐으면 그냥 Enter) - 화면에 안 보여요: ").strip()
        if pw:
            self.store.set("obs:password", pw)
        else:
            self.store.delete("obs:password")
        self._test_obs(print)

    def _test_obs(self, say) -> str:
        from jarvis.parts.obs import ObsControl

        self.acc.set_extra("obs", {"added": True})
        try:
            r = ObsControl(self.cfg, secrets=self.store).call(op="scenes")
            line = f"[O] OBS: 장면 {len(r['scenes'])}개, 지금 '{r['scene']}'"
        except Exception as e:
            line = f"[X] OBS: {e}"
        say(line)
        return line

    # --- 목록 -----------------------------------------------------------------
    def show(self) -> None:
        d = self.acc.load()
        print(f"\n비밀값 저장 위치: {self.store.where}")
        for kind, title in (("mail", "메일"), ("calendar", "일정"), ("home", "스마트홈")):
            print(f"[{title}]")
            for a in d.get(kind, []):
                print(f"  {a['id']}: {a.get('address') or a.get('url') or a.get('bridge') or a.get('devices_json') or ''}")
        tg = d.get("telegram") or {}
        print("[텔레그램] " + ("연결됨" if tg.get("chat_id") else "봇 토큰만 있음" if self.store.get("telegram:token") else "없음"))

    def test_all(self) -> list[str]:
        """연결한 것을 모두 실제로 붙여 본다."""
        from datetime import datetime, timedelta

        from jarvis.parts.calendar import backend_for
        from jarvis.parts.home import BACKENDS
        from jarvis.parts.mail import Mailbox

        out = []
        for a in self.acc.list("mail"):
            try:
                out.append("[O] " + Mailbox(a, self.store).test())
            except Exception as e:
                out.append(f"[X] {a['id']}: {e}")
        now = datetime.now().astimezone()
        for a in self.acc.list("calendar"):
            try:
                out.append(f"[O] {a['id']}: 앞으로 7일 일정 {len(backend_for(a, self.store).events(now, now + timedelta(days=7)))}개")
            except Exception as e:
                out.append(f"[X] {a['id']}: {e}")
        for a in self.acc.list("home"):
            try:
                out.append(f"[O] {a['id']}: 기기 {len(BACKENDS[a['provider']](a, self.store).devices())}개")
            except Exception as e:
                out.append(f"[X] {a['id']}: {e}")
        if self.store.get("telegram:token"):
            try:
                import json
                import urllib.request

                with urllib.request.urlopen(f"https://api.telegram.org/bot{self.store.get('telegram:token')}/getMe", timeout=15) as r:
                    me = json.loads(r.read().decode())["result"]
                tg = (self.acc.get_extra("telegram") or {}).get("chat_id")
                out.append(f"[O] 텔레그램 봇 @{me.get('username')}" + (" (대화방 연결됨)" if tg else " (아직 /start 코드를 안 보냄)"))
            except Exception as e:
                out.append(f"[X] 텔레그램: {e}")
        if (self.acc.get_extra("obs") or {}).get("added"):
            out.append(self._test_obs(lambda _x: None))
        for line in out or ["연결한 것이 없어요."]:
            print(line)
        return out

    def remove(self) -> None:
        self.show()
        acc_id = _ask("지울 이름 (예: naver-1)")
        for kind in ("mail", "calendar", "home"):
            if self.acc.remove(kind, acc_id):
                for pre in (kind, "mstoken", "gtoken"):
                    self.store.delete(f"{pre}:{acc_id}")
                print(f"{acc_id} 연결을 지웠어요 (저장한 비밀번호·토큰도).")
                return
        print("그 이름이 없어요.")

    def run(self) -> None:
        menu = {"1": ("메일 추가", self.add_mail), "2": ("일정 추가", self.add_calendar), "3": ("스마트홈 추가", self.add_home),
                "4": ("텔레그램 연결 (밖에서 휴대폰으로)", self.add_telegram), "5": ("목록 보기", self.show), "6": ("연결 지우기", self.remove),
                "7": ("연결 시험 (모두 실제로 붙여 보기)", self.test_all), "8": ("OBS 방송 프로그램 연결", self.add_obs)}
        while True:
            print("\n=== 자비스 연결 ===")
            for k, (t, _) in menu.items():
                print(f"  {k}. {t}")
            print("  0. 끝")
            v = input("번호: ").strip()
            if v in ("0", "q", ""):
                return
            if v in menu:
                try:
                    menu[v][1]()
                except (KeyboardInterrupt, EOFError):
                    print("\n취소했어요.")
