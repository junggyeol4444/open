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


def _wait_code(port: int, path: str, timeout: float = 300.0) -> tuple[str, str]:
    """브라우저가 돌아오는 주소(http://localhost:port/path?code=..&state=..)를 한 번 받는다. 내 PC 에서만 받음."""
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from urllib.parse import parse_qs, urlparse

    got = {}

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            u = urlparse(self.path)
            if u.path == path:
                q = parse_qs(u.query)
                got["code"], got["state"] = q.get("code", [""])[0], q.get("state", [""])[0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write("자비스: 연결을 받았어요. 이 창은 닫아도 돼요.".encode("utf-8"))

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", port), H)
    srv.timeout = timeout
    try:
        srv.handle_request()
    finally:
        srv.server_close()
    return got.get("code", ""), got.get("state", "")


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

    # --- 치지직 -----------------------------------------------------------------
    def add_chzzk(self, open_browser=None, wait_code=None) -> None:
        """치지직 공식 Open API 연결: 앱 Client ID·Secret 저장 -> 브라우저에서 허락 -> 토큰 저장."""
        import secrets as _s
        import webbrowser

        from jarvis.remote.chzzk import ChzzkAuth

        port = 8766
        redirect = f"http://localhost:{port}/chzzk"
        print("\n치지직 개발자 센터에서 애플리케이션을 등록하세요 (공식 문서: https://chzzk.gitbook.io/chzzk).")
        print(f"  - 로그인 리디렉션 URL: {redirect}")
        print("  - 권한(API Scope): '채팅 메시지 조회' (방송 제목·카테고리를 말로 바꾸려면 '방송 설정 조회', '방송 설정 변경', 채팅창에 글·공지를 올리려면 '채팅 메시지 쓰기', '채팅 공지 쓰기', 채팅 설정은 '채팅 설정 조회', '채팅 설정 변경', 팔로워·구독자는 '유저 정보 조회', '채널 팔로워 조회', '채널 구독자 조회'도)")
        cid = _ask("Client ID")
        sec = getpass.getpass("Client Secret - 화면에 안 보여요: ").strip()
        if not cid or not sec:
            return
        self.store.set_json("chzzk:app", {"client_id": cid, "client_secret": sec})
        auth = ChzzkAuth(self.store)
        state = _s.token_urlsafe(12)
        url = auth.login_url(cid, redirect, state)
        print("브라우저에서 치지직 로그인 후 허락해 주세요. 안 열리면 이 주소를 여세요:\n" + url)
        (open_browser or webbrowser.open)(url)
        code, got_state = (wait_code or _wait_code)(port, "/chzzk")
        if not code or got_state != state:
            print("허락을 받지 못했어요 (state 가 다르거나 시간 초과).")
            return
        auth.exchange(code, state)
        print("치지직 연결 완료. 자비스를 다시 켜면 방송 채팅을 받아요.")

    # --- 디스코드 -----------------------------------------------------------------
    def add_discord(self) -> None:
        print("\n디스코드는 개인 계정 자동화(셀프봇)가 금지라서 '봇'으로 연결해요.")
        print("1) https://discord.com/developers/applications 에서 앱을 만들고 Bot 메뉴에서 토큰을 받으세요.")
        print("2) 같은 Bot 메뉴에서 'Message Content Intent'를 켜세요 (채널 글 내용을 읽으려면 필요).")
        print("3) OAuth2 > URL Generator 에서 bot 을 골라 만든 주소로 봇을 정결 님 서버에 넣으세요.")
        tok = getpass.getpass("봇 토큰 - 화면에 안 보여요: ").strip()
        if not tok:
            return
        self.store.set("discord:token", tok)
        print("알릴 채널 ID 와 정결 님 사용자 ID 는 jarvis.toml 의 [connect] discord_channels, discord_user_id 에 넣으세요.")
        print("(디스코드 설정 > 고급 > 개발자 모드를 켜면 채널·사용자를 오른쪽 클릭해서 ID 를 복사할 수 있어요.)")

    # --- 유튜브 --------------------------------------------------------------------
    def add_youtube(self) -> None:
        print("\n유튜브 라이브 채팅은 공개 라이브면 API 키로 읽을 수 있어요 (YouTube Data API v3).")
        print("구글 클라우드 콘솔에서 프로젝트를 만들고 'YouTube Data API v3'를 사용 설정한 뒤, 사용자 인증 정보 > API 키를 만드세요.")
        print("키는 이 PC 의 자격 증명 관리자에만 저장해요. 하루 쿼터 10,000 이라 채팅은 15초마다 가져와요.")
        key = getpass.getpass("API 키 - 화면에 안 보여요: ").strip()
        if key:
            self.store.set("youtube:key", key)
            print("저장했어요. 내 채널 ID(UC로 시작)는 jarvis.toml 의 [connect] youtube_channel_id 에 넣으면 주소 없이 지금 라이브를 찾아요.")

    def add_minecraft(self) -> None:
        print("\n마인크래프트 서버의 server.properties 에 enable-rcon=true, rcon.password=비밀번호, rcon.port(기본 25575)를 넣고 서버를 다시 켜세요.")
        print("주소와 포트는 jarvis.toml 의 [connect] mc_host / mc_port (기본 127.0.0.1:25575).")
        pw = getpass.getpass("RCON 비밀번호 - 화면에 안 보여요: ").strip()
        if not pw:
            return
        self.store.set("mc:rcon", pw)
        from jarvis.remote.rcon import Rcon, strip_colors

        c = self.cfg.connect
        r = Rcon(c.mc_host, c.mc_port, pw)
        try:
            print("연결 시험: " + strip_colors(r.command("list")))
        except Exception as e:
            print(f"저장은 했지만 지금 붙지 못했어요: {e} (서버가 켜져 있는지, 포트가 맞는지 확인)")
        finally:
            r.close()

    def add_zabbix(self) -> None:
        print("\n자빅스 웹 화면에서 사용자 > API 토큰 > API 토큰 만들기로 토큰을 만드세요 (보기만 할 거라 읽기 권한 사용자로 충분해요).")
        print("주소는 jarvis.toml 의 [connect] zabbix_url (예: http://192.168.0.10/zabbix). 토큰은 이 PC 의 자격 증명 관리자에만 저장해요.")
        url = self.cfg.connect.zabbix_url or _ask("연결 시험할 자빅스 주소 (저장은 jarvis.toml 에 직접)", "")
        tok = getpass.getpass("API 토큰 - 화면에 안 보여요: ").strip()
        if not tok:
            return
        self.store.set("zabbix:token", tok)
        if not url:
            print("토큰은 저장했어요. 주소를 jarvis.toml 의 [connect] zabbix_url 에 넣어 주세요.")
            return
        if not self.cfg.connect.zabbix_url:
            print(f"jarvis.toml 의 [connect] zabbix_url = \"{url}\" 로 넣어야 자비스가 써요.")
        from jarvis.remote.zabbix import Zabbix

        try:
            ps = Zabbix(url, tok).problems(0, limit=5)
            print(f"연결 시험: 열린 문제 {len(ps)}개 이상 받아 왔어요.")
        except Exception as e:
            print(f"저장은 했지만 지금 붙지 못했어요: {e}")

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
                "7": ("연결 시험 (모두 실제로 붙여 보기)", self.test_all), "8": ("OBS 방송 프로그램 연결", self.add_obs),
                "9": ("치지직 방송 채팅 연결", self.add_chzzk), "10": ("디스코드 봇 연결 (새 메시지 알림)", self.add_discord),
                "11": ("유튜브 라이브 채팅 (API 키)", self.add_youtube),
                "12": ("마인크래프트 서버 (RCON)", self.add_minecraft),
                "13": ("자빅스 서버 감시 (API 토큰)", self.add_zabbix)}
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
