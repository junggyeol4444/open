"""마이크로소프트·구글 로그인.

마이크로소프트 (Outlook 메일·일정)
- 2024-09-16 부터 Outlook.com 은 비밀번호(기본 인증)로 IMAP/SMTP 에 못 붙고 OAuth2 만 된다 (Microsoft 지원 문서).
- msal(MIT) 의 '장치 코드' 방식: 화면에 나온 주소에서 코드를 넣고 로그인하면 끝. 그 뒤엔 토큰을 알아서 갱신.
- 앱 등록(Azure, 무료)에서 받은 '애플리케이션(클라이언트) ID' 가 필요하다. `jarvis 연결` 이 등록 방법을 안내한다.

구글 (구글 캘린더 쓰기, 원하면 Gmail 도)
- google-auth-oauthlib(Apache-2.0) 의 데스크톱 앱 방식: 브라우저가 열리고 로그인하면 끝.
- 구글 클라우드에서 만든 '데스크톱 앱' OAuth 클라이언트 JSON 이 필요하다 (구글 공식 빠른 시작 문서와 같은 방법).

토큰은 SecretStore 에만 둔다.
"""

from __future__ import annotations

import json
import logging

log = logging.getLogger(__name__)

MS_AUTHORITY = "https://login.microsoftonline.com/common"
MS_IMAP = ["https://outlook.office.com/IMAP.AccessAsUser.All"]
MS_SMTP = ["https://outlook.office.com/SMTP.Send"]
MS_CALENDAR = ["Calendars.ReadWrite"]

GOOGLE_CALENDAR = ["https://www.googleapis.com/auth/calendar"]
GOOGLE_MAIL = ["https://mail.google.com/"]


def xoauth2(user: str, token: str) -> str:
    """IMAP/SMTP XOAUTH2 문자열 (Microsoft 문서의 형식: user=...^Aauth=Bearer ...^A^A)."""
    return f"user={user}\x01auth=Bearer {token}\x01\x01"


# --- 마이크로소프트 -----------------------------------------------------------
class MicrosoftAuth:
    def __init__(self, store, key: str, client_id: str) -> None:
        import msal

        self.store, self.key = store, f"mstoken:{key}"
        self.cache = msal.SerializableTokenCache()
        saved = store.get(self.key)
        if saved:
            self.cache.deserialize(saved)
        self.app = msal.PublicClientApplication(client_id, authority=MS_AUTHORITY, token_cache=self.cache)

    def _persist(self) -> None:
        if self.cache.has_state_changed:
            self.store.set(self.key, self.cache.serialize())

    def login(self, scopes: list[str], say=print) -> str:
        """처음 한 번: 장치 코드로 로그인. 로그인한 계정 주소를 돌려준다."""
        flow = self.app.initiate_device_flow(scopes=scopes + ["offline_access"] if "offline_access" not in scopes else scopes)
        if "user_code" not in flow:
            raise RuntimeError(f"로그인 시작 실패: {flow.get('error_description') or flow}")
        say(flow["message"])
        r = self.app.acquire_token_by_device_flow(flow)
        if "access_token" not in r:
            raise RuntimeError(f"로그인 실패: {r.get('error_description') or r.get('error')}")
        self._persist()
        return (r.get("id_token_claims") or {}).get("preferred_username", "")

    def token(self, scopes: list[str]) -> str:
        accounts = self.app.get_accounts()
        r = self.app.acquire_token_silent(scopes, account=accounts[0]) if accounts else None
        self._persist()
        if not r or "access_token" not in r:
            raise RuntimeError("마이크로소프트 로그인이 풀렸어요. `jarvis 연결` 에서 다시 로그인해 주세요.")
        return r["access_token"]


# --- 구글 ---------------------------------------------------------------------
class GoogleAuth:
    def __init__(self, store, key: str) -> None:
        self.store, self.key = store, f"gtoken:{key}"

    def login(self, client_json: str, scopes: list[str]) -> None:
        from google_auth_oauthlib.flow import InstalledAppFlow

        flow = InstalledAppFlow.from_client_config(json.loads(client_json), scopes)
        creds = flow.run_local_server(port=0, open_browser=True)
        self.store.set(self.key, creds.to_json())

    def credentials(self, scopes: list[str]):
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials

        raw = self.store.get(self.key)
        if not raw:
            raise RuntimeError("구글 로그인이 없어요. `jarvis 연결` 에서 로그인해 주세요.")
        creds = Credentials.from_authorized_user_info(json.loads(raw), scopes)
        if not creds.valid:
            if creds.expired and creds.refresh_token:
                creds.refresh(Request())
                self.store.set(self.key, creds.to_json())
            else:
                raise RuntimeError("구글 로그인이 풀렸어요. `jarvis 연결` 에서 다시 로그인해 주세요.")
        return creds

    def token(self, scopes: list[str]) -> str:
        return self.credentials(scopes).token
