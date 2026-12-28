"""메일 부품: 여러 계정(Gmail, 네이버, 다음, iCloud, Outlook, 그 밖의 IMAP)을 한 곳에서.

파이썬 기본 imaplib/smtplib 만 쓴다 (설치할 것 없음).
서비스별 서버 주소와 로그인 방법 (2026-12 각 회사 안내 확인)
- Gmail   : imap.gmail.com:993 / smtp.gmail.com:465, 2단계 인증 + 앱 비밀번호 (또는 구글 로그인)
- 네이버  : imap.naver.com:993 / smtp.naver.com:587, 메일 설정에서 IMAP/SMTP 사용 + 2단계 인증 + 애플리케이션 비밀번호
- 다음    : imap.daum.net:993 / smtp.daum.net:465
- iCloud  : imap.mail.me.com:993 / smtp.mail.me.com:587, 앱 암호
- Outlook : outlook.office365.com:993 / smtp-mail.outlook.com:587, 비밀번호 로그인은 2024-09-16 에 막혀서 마이크로소프트 로그인(OAuth2)

읽기는 메일을 '읽음'으로 바꾸지 않는다 (BODY.PEEK). 보내기는 늘 먼저 물어본다 (안전 장치).
"""

from __future__ import annotations

import email
import email.utils
import imaplib
import logging
import re
import smtplib
import time
from dataclasses import asdict, dataclass
from email.header import decode_header, make_header
from email.message import EmailMessage

from jarvis.core.part import Kind, Needs, Part

log = logging.getLogger(__name__)

PROVIDERS = {
    "gmail": {"label": "Gmail", "imap": ("imap.gmail.com", 993), "smtp": ("smtp.gmail.com", 465, "ssl"), "auth": "password",
              "help": "구글 계정 > 보안 > 2단계 인증을 켜고 '앱 비밀번호'를 만들어 넣으세요 (16자리)."},
    "naver": {"label": "네이버 메일", "imap": ("imap.naver.com", 993), "smtp": ("smtp.naver.com", 587, "starttls"), "auth": "password",
              "help": "네이버 메일 > 환경설정 > POP3/IMAP 설정에서 'IMAP/SMTP 사용'을 켜고, 네이버 2단계 인증의 '애플리케이션 비밀번호'를 만들어 넣으세요."},
    "daum": {"label": "다음 메일", "imap": ("imap.daum.net", 993), "smtp": ("smtp.daum.net", 465, "ssl"), "auth": "password",
             "help": "다음 메일 > 환경설정 > IMAP/POP3 에서 IMAP 사용을 켜고 다음(카카오) 계정 주소와 비밀번호를 넣으세요. 로그인이 거부되면 다음 메일 고객센터의 IMAP 안내를 확인해 주세요."},
    "icloud": {"label": "iCloud 메일", "imap": ("imap.mail.me.com", 993), "smtp": ("smtp.mail.me.com", 587, "starttls"), "auth": "password",
               "help": "appleid.apple.com > 로그인 및 보안 > 앱 암호에서 만든 암호를 넣으세요."},
    "outlook": {"label": "Outlook / Hotmail", "imap": ("outlook.office365.com", 993), "smtp": ("smtp-mail.outlook.com", 587, "starttls"),
                "auth": "microsoft", "help": "마이크로소프트 로그인으로 연결해요 (비밀번호 방식은 2024-09-16 에 막힘). outlook.com 설정에서 IMAP 을 켜세요."},
    "custom": {"label": "그 밖의 메일(IMAP)", "imap": ("", 993), "smtp": ("", 587, "starttls"), "auth": "password", "help": ""},
}


def _dec(v) -> str:
    if not v:
        return ""
    try:
        return str(make_header(decode_header(v)))
    except Exception:
        return str(v)


def _text_of(msg) -> str:
    """본문 글만 (html 이면 태그를 걷어 냄)."""
    plain, html = [], []
    for part in msg.walk() if msg.is_multipart() else [msg]:
        if part.get_content_maintype() == "multipart" or part.get("Content-Disposition", "").startswith("attachment"):
            continue
        payload = part.get_payload(decode=True)
        if payload is None:
            continue
        cs = part.get_content_charset() or "utf-8"
        for enc in (cs, "utf-8", "cp949"):
            try:
                txt = payload.decode(enc)
                break
            except Exception:
                continue
        else:
            txt = payload.decode("utf-8", "replace")
        (html if part.get_content_type() == "text/html" else plain).append(txt)
    if plain:
        return "\n".join(plain).strip()
    raw = "\n".join(html)
    raw = re.sub(r"(?is)<(script|style).*?</\1>", "", raw)
    raw = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>", "\n", raw)
    raw = re.sub(r"<[^>]+>", "", raw)
    import html as _h

    return re.sub(r"\n\s*\n+", "\n\n", _h.unescape(raw)).strip()


def _attachments(msg) -> list[str]:
    out = []
    for part in msg.walk():
        fn = part.get_filename()
        if fn:
            out.append(_dec(fn))
    return out


def _attachment_parts(msg) -> list[tuple[str, bytes]]:
    """(파일 이름, 내용). 이름 있는 부분만 (본문에 붙은 그림처럼 이름 없는 건 뺌)."""
    out = []
    for part in msg.walk():
        fn = part.get_filename()
        if not fn or part.get_content_maintype() == "multipart":
            continue
        data = part.get_payload(decode=True)
        if data is not None:
            out.append((_dec(fn), data))
    return out


def decode_mutf7(s: str) -> str:
    """IMAP 메일함 이름의 수정 UTF-7 (RFC 3501 5.1.3): '&...-' 안은 ','를 '/'로 바꾼 base64 의 UTF-16BE, '&-'는 '&'."""
    import base64

    out, i = [], 0
    while i < len(s):
        if s[i] == "&":
            j = s.find("-", i)
            if j < 0:
                out.append(s[i:])
                break
            chunk = s[i + 1:j]
            if not chunk:
                out.append("&")
            else:
                b = chunk.replace(",", "/")
                b += "=" * (-len(b) % 4)
                try:
                    out.append(base64.b64decode(b).decode("utf-16-be"))
                except Exception:
                    out.append(s[i:j + 1])
            i = j + 1
        else:
            out.append(s[i])
            i += 1
    return "".join(out)


def attachment_uids(data) -> set[str]:
    """UID FETCH (BODYSTRUCTURE) 응답에서 첨부('attachment' 표시)가 있는 메일의 UID. 파일 이름이 리터럴로 오는 것도 이어 붙여 봄."""
    rows, cur = [], b""
    for d in data:
        part = (d[0] + b" " + d[1]) if isinstance(d, tuple) else (d or b"")
        if re.match(rb"\d+ \(", part) and cur:
            rows.append(cur)
            cur = b""
        cur += part
    if cur:
        rows.append(cur)
    out = set()
    for r_ in rows:
        mu = re.search(rb"UID (\d+)", r_)
        if mu and re.search(rb'\("attachment"', r_, re.I):
            out.add(mu.group(1).decode())
    return out


@dataclass
class MailItem:
    account: str
    uid: str
    sender: str
    subject: str
    date: str
    seen: bool = False
    snippet: str = ""

    def line(self) -> str:
        return f"[{self.account}#{self.uid}] {self.date} {self.sender} - {self.subject}"


class Mailbox:
    """계정 하나."""

    def __init__(self, acc: dict, store, imap_factory=None, smtp_factory=None) -> None:
        self.acc = acc
        self.store = store
        p = PROVIDERS.get(acc.get("provider", "custom"), PROVIDERS["custom"])
        self.imap_host = acc.get("imap_host") or p["imap"][0]
        self.imap_port = int(acc.get("imap_port") or p["imap"][1])
        self.smtp_host = acc.get("smtp_host") or p["smtp"][0]
        self.smtp_port = int(acc.get("smtp_port") or p["smtp"][1])
        self.smtp_mode = acc.get("smtp_mode") or p["smtp"][2]
        self.auth = acc.get("auth") or p["auth"]
        self.user = acc.get("username") or acc.get("address", "")
        # 파이썬 imaplib·smtplib 은 따로 안 넘기면 서버 인증서를 확인하지 않아서, 확인하는 설정을 넘긴다
        import ssl

        self.ssl = ssl.create_default_context(cafile=acc.get("cafile") or None)
        self.imap_factory = imap_factory or (lambda h, port: imaplib.IMAP4_SSL(h, port, ssl_context=self.ssl, timeout=30))
        self.smtp_factory = smtp_factory

    @property
    def name(self) -> str:
        return self.acc.get("id", "mail")

    def _token(self, scopes_kind: str) -> str:
        from jarvis.connect import oauth

        if self.auth == "microsoft":
            ms = oauth.MicrosoftAuth(self.store, self.name, self.acc["client_id"])
            return ms.token(oauth.MS_IMAP if scopes_kind == "imap" else oauth.MS_SMTP)
        g = oauth.GoogleAuth(self.store, self.name)
        return g.token(oauth.GOOGLE_MAIL)

    def _imap(self):
        m = self.imap_factory(self.imap_host, self.imap_port)
        if self.auth == "password":
            pw = self.store.get(f"mail:{self.name}")
            if not pw:
                raise RuntimeError(f"{self.name}: 비밀번호가 없어요. `jarvis 연결` 에서 넣어 주세요.")
            m.login(self.user, pw)
        else:
            from jarvis.connect.oauth import xoauth2

            tok = self._token("imap")
            m.authenticate("XOAUTH2", lambda _: xoauth2(self.user, tok).encode())
        return m

    def _smtp(self):
        if self.smtp_factory is not None:
            s = self.smtp_factory(self.smtp_host, self.smtp_port)
        elif self.smtp_mode == "ssl":
            s = smtplib.SMTP_SSL(self.smtp_host, self.smtp_port, context=self.ssl, timeout=30)
        else:
            s = smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=30)
            s.ehlo()
            s.starttls(context=self.ssl)
            s.ehlo()
        if self.auth == "password":
            s.login(self.user, self.store.get(f"mail:{self.name}") or "")
        else:
            import base64

            from jarvis.connect.oauth import xoauth2

            tok = self._token("smtp")
            code, resp = s.docmd("AUTH", "XOAUTH2 " + base64.b64encode(xoauth2(self.user, tok).encode()).decode())
            if code != 235:
                raise RuntimeError(f"메일 서버 로그인 실패: {code} {resp!r}")
        return s

    # --- 읽기 ---------------------------------------------------------------
    def _fetch_headers(self, m, uids: list[bytes], who: str = "From") -> list[MailItem]:
        out = []
        if not uids:
            return out
        typ, data = m.uid("fetch", b",".join(uids), "(FLAGS BODY.PEEK[HEADER.FIELDS (FROM TO SUBJECT DATE)])")
        for item in data or []:
            if not isinstance(item, tuple):
                continue
            meta, raw = item[0].decode("ascii", "replace"), item[1]
            uid = re.search(r"UID (\d+)", meta)
            hdr = email.message_from_bytes(raw)
            name, addr = email.utils.parseaddr(_dec(hdr.get(who)))
            try:
                dt = email.utils.parsedate_to_datetime(hdr.get("Date"))
                date = dt.astimezone().strftime("%m-%d %H:%M")
            except Exception:
                date = ""
            out.append(MailItem(self.name, uid.group(1) if uid else "?", name or addr, _dec(hdr.get("Subject")) or "(제목 없음)",
                                date, seen="\\Seen" in meta))
        return out

    _SENT_NAMES = ("sent", "sent mail", "sent items", "sent messages", "[gmail]/sent mail", "보낸편지함", "보낸 편지함", "보낸메일함")

    def _sent_folder(self, m) -> str | None:
        """보낸 메일함 이름 (서버가 준 그대로). RFC 6154 의 \\Sent 표시를 먼저, 없으면 흔한 이름."""
        typ, data = m.list()
        if typ != "OK":
            return None
        found = []
        for line in data or []:
            if not isinstance(line, bytes):
                continue
            s = line.decode("ascii", "replace")
            mm = re.match(r'\((?P<flags>[^)]*)\)\s+(?:"[^"]*"|NIL)\s+(?P<name>.+)$', s)
            if not mm:
                continue
            name = mm.group("name").strip()
            if name.startswith('"') and name.endswith('"'):
                name = name[1:-1].replace('\\"', '"')
            if "\\sent" in mm.group("flags").lower():
                return name
            found.append(name)
        for name in found:
            if decode_mutf7(name).strip().lower() in self._SENT_NAMES:
                return name
        return None

    def sent(self, limit: int = 10, days: int = 7) -> list[MailItem]:
        """보낸 메일 (받는 사람을 MailItem.sender 칸에 넣음). 보낸 메일함을 못 찾으면 RuntimeError."""
        m = self._imap()
        try:
            box = self._sent_folder(m)
            if box is None:
                raise RuntimeError(f"{self.name}: 보낸 메일함을 못 찾았어요")
            typ, _ = m.select('"' + box.replace('"', '\\"') + '"', readonly=True)
            if typ != "OK":
                raise RuntimeError(f"{self.name}: 보낸 메일함을 못 열었어요")
            since = time.strftime("%d-%b-%Y", time.localtime(time.time() - days * 86400))
            typ, data = m.uid("search", None, f"(SINCE {since})")
            uids = (data[0] or b"").split()[-limit:]
            items = self._fetch_headers(m, uids, who="To")
            return sorted(items, key=lambda x: int(x.uid) if x.uid.isdigit() else 0, reverse=True)
        finally:
            try:
                m.logout()
            except Exception:
                pass

    def recent(self, limit: int = 10, unread_only: bool = True, days: int = 7) -> list[MailItem]:
        m = self._imap()
        try:
            m.select("INBOX", readonly=True)
            since = time.strftime("%d-%b-%Y", time.localtime(time.time() - days * 86400))
            crit = f"(UNSEEN SINCE {since})" if unread_only else f"(SINCE {since})"
            typ, data = m.uid("search", None, crit)
            uids = (data[0] or b"").split()[-limit:]
            items = self._fetch_headers(m, uids)
            return sorted(items, key=lambda x: int(x.uid) if x.uid.isdigit() else 0, reverse=True)
        finally:
            try:
                m.logout()
            except Exception:
                pass

    def flagged(self, limit: int = 10, days: int = 30) -> list[MailItem]:
        """별표·깃발 표시한 메일 (IMAP SEARCH FLAGGED). 읽음 상태는 바꾸지 않음."""
        m = self._imap()
        try:
            m.select("INBOX", readonly=True)
            since = time.strftime("%d-%b-%Y", time.localtime(time.time() - days * 86400))
            typ, data = m.uid("search", None, f"(FLAGGED SINCE {since})")
            uids = (data[0] or b"").split()[-limit:] if data else []
            items = self._fetch_headers(m, uids)
            return sorted(items, key=lambda x: int(x.uid) if x.uid.isdigit() else 0, reverse=True)
        finally:
            try:
                m.logout()
            except Exception:
                pass

    def with_attachments(self, limit: int = 10, days: int = 30, scan: int = 200) -> list[MailItem]:
        """첨부 파일이 있는 메일: 최근 메일의 BODYSTRUCTURE(RFC 3501)에서 'attachment' 표시를 봄. 본문은 받지 않고 읽음 상태도 안 바꿈.
        IMAP SEARCH 에는 '첨부 있음' 조건이 없어서 이렇게 함."""
        m = self._imap()
        try:
            m.select("INBOX", readonly=True)
            since = time.strftime("%d-%b-%Y", time.localtime(time.time() - days * 86400))
            typ, data = m.uid("search", None, f"(SINCE {since})")
            uids = (data[0] or b"").split()[-scan:] if data else []
            if not uids:
                return []
            typ, data = m.uid("fetch", b",".join(uids), "(BODYSTRUCTURE)")
            hits = attachment_uids(data or [])
            items = self._fetch_headers(m, [u for u in uids if u.decode() in hits][-limit:])
            return sorted(items, key=lambda x: int(x.uid) if x.uid.isdigit() else 0, reverse=True)
        finally:
            try:
                m.logout()
            except Exception:
                pass

    def count(self, unread_only: bool = True, days: int = 7, today: bool = False) -> int:
        """개수만 (UID SEARCH 결과 개수). today 면 오늘 온 것 전부, 아니면 최근 days 일 (unread_only 면 안 읽은 것만)."""
        m = self._imap()
        try:
            m.select("INBOX", readonly=True)
            since = time.strftime("%d-%b-%Y", time.localtime(time.time() - (0 if today else days * 86400)))
            crit = f"(SINCE {since})" if today or not unread_only else f"(UNSEEN SINCE {since})"
            typ, data = m.uid("search", None, crit)
            return len((data[0] or b"").split()) if data else 0
        finally:
            try:
                m.logout()
            except Exception:
                pass

    def search(self, query: str, limit: int = 10, days: int = 60) -> list[MailItem]:
        """서버마다 한글 검색 지원이 달라서, 최근 메일 제목·보낸 사람을 받아서 내 PC 에서 찾는다."""
        items = self.recent(limit=400, unread_only=False, days=days)
        words = [w for w in re.split(r"\s+", query.strip()) if w]
        hit = [i for i in items if all(w.lower() in (i.subject + " " + i.sender).lower() for w in words)]
        return hit[:limit]

    def set_seen(self, uids: list[str], seen: bool = True) -> int:
        """읽음/안 읽음 표시 (IMAP UID STORE +FLAGS/-FLAGS (\\Seen)). 메일은 지우거나 옮기지 않음."""
        return self._store_flag(uids, "\\Seen", seen)

    def set_flagged(self, uids: list[str], on: bool = True) -> int:
        """별표(중요) 표시 (IMAP 시스템 플래그 \\Flagged, RFC 3501 2.3.2). 메일은 지우거나 옮기지 않음."""
        return self._store_flag(uids, "\\Flagged", on)

    def _store_flag(self, uids: list[str], flag: str, on: bool) -> int:
        if flag not in ("\\Seen", "\\Flagged"):   # \\Deleted 같은 것은 절대 안 붙임
            raise ValueError(flag)
        uids = [u for u in uids if str(u).isdigit()]
        if not uids:
            return 0
        m = self._imap()
        try:
            m.select("INBOX")   # 읽기 전용이 아니게 열어야 표시를 바꿀 수 있음
            typ, _ = m.uid("STORE", ",".join(uids).encode(), "+FLAGS" if on else "-FLAGS", f"({flag})")
            if typ != "OK":
                raise RuntimeError(f"{self.name}: 메일 표시를 못 바꿨어요 ({typ})")
            return len(uids)
        finally:
            try:
                m.logout()
            except Exception:
                pass

    def attachments(self, uid: str) -> list[tuple[str, bytes]]:
        """메일을 '읽음'으로 바꾸지 않고(BODY.PEEK) 통째로 받아서 첨부 파일만 꺼냄."""
        m = self._imap()
        try:
            m.select("INBOX", readonly=True)
            typ, data = m.uid("fetch", uid.encode(), "(BODY.PEEK[])")
            raw = next((d[1] for d in data or [] if isinstance(d, tuple)), None)
            if raw is None:
                raise RuntimeError(f"{self.name}#{uid} 메일을 못 찾았어요")
            return _attachment_parts(email.message_from_bytes(raw))
        finally:
            try:
                m.logout()
            except Exception:
                pass

    def read(self, uid: str) -> dict:
        m = self._imap()
        try:
            m.select("INBOX", readonly=True)
            typ, data = m.uid("fetch", uid.encode(), "(BODY.PEEK[])")
            raw = next((d[1] for d in data or [] if isinstance(d, tuple)), None)
            if raw is None:
                raise RuntimeError(f"{self.name}#{uid} 메일을 못 찾았어요")
            msg = email.message_from_bytes(raw)
            return {"account": self.name, "uid": uid, "from": _dec(msg.get("From")), "to": _dec(msg.get("To")),
                    "subject": _dec(msg.get("Subject")), "date": msg.get("Date", ""), "message_id": msg.get("Message-ID", ""),
                    "reply_to": _dec(msg.get("Reply-To")), "text": _text_of(msg)[:20000], "attachments": _attachments(msg)}
        finally:
            try:
                m.logout()
            except Exception:
                pass

    # --- 보내기 -------------------------------------------------------------
    def send(self, to: str, subject: str, body: str, in_reply_to: str = "") -> str:
        msg = EmailMessage()
        msg["From"] = self.acc.get("address", self.user)
        msg["To"] = to
        msg["Subject"] = subject
        msg["Date"] = email.utils.formatdate(localtime=True)
        msg["Message-ID"] = email.utils.make_msgid()
        if in_reply_to:
            msg["In-Reply-To"] = in_reply_to
            msg["References"] = in_reply_to
        msg.set_content(body)
        s = self._smtp()
        try:
            s.send_message(msg)
        finally:
            try:
                s.quit()
            except Exception:
                pass
        return msg["Message-ID"]

    def test(self) -> str:
        n = len(self.recent(limit=5, unread_only=False, days=3))
        return f"{self.name}: 받은편지함 연결 성공 (최근 3일 메일 {n}개 확인)"


class MailHub(Part):
    kind = Kind.MAIL
    name = "mail-hub"
    needs = Needs(30, 0)
    source = "파이썬 기본 imaplib·smtplib, Outlook 로그인 msal(MIT), 구글 로그인 google-auth-oauthlib(Apache-2.0)"
    license = "PSF (파이썬 기본), MIT, Apache-2.0"

    def __init__(self, config, accounts=None, store=None, imap_factory=None, smtp_factory=None) -> None:
        super().__init__(config)
        from jarvis.connect.accounts import Accounts
        from jarvis.connect.secrets import SecretStore

        self.accounts = accounts or Accounts(config.data_dir)
        self.store = store or SecretStore(config.data_dir)
        self.imap_factory = imap_factory
        self.smtp_factory = smtp_factory
        self.seen_uids: dict[str, set] = {}

    def available(self) -> bool:
        return bool(self.accounts.list("mail"))

    def boxes(self, account: str = "") -> list[Mailbox]:
        out = []
        for a in self.accounts.list("mail"):
            if account and account not in (a["id"], a.get("address", ""), a.get("provider", "")):
                continue
            out.append(Mailbox(a, self.store, self.imap_factory, self.smtp_factory))
        return out

    def box(self, account: str) -> Mailbox:
        bs = self.boxes(account)
        if not bs:
            raise RuntimeError(f"'{account}' 메일 계정이 없어요")
        return bs[0]

    def _call(self, op: str = "recent", account: str = "", **kw):
        if op == "accounts":
            return self.accounts.list("mail")
        if op in ("recent", "search", "from"):
            items, errors = [], []
            for b in self.boxes(account):
                try:
                    if op == "from":   # 보낸 사람(이름·주소)에 그 말이 들어간 것만, 최근 것부터
                        who = str(kw.get("name", "")).lower().replace(" ", "")
                        got = b.recent(limit=400, unread_only=False, days=int(kw.get("days", 14)))
                        items += [i for i in got if who and who in i.sender.lower().replace(" ", "")][: kw.get("limit", 10)]
                    elif op == "recent":
                        items += b.recent(limit=kw.get("limit", 10), unread_only=kw.get("unread_only", True), days=int(kw.get("days", 7)))
                    else:
                        items += b.search(kw.get("query", ""), limit=kw.get("limit", 10))
                except Exception as e:
                    errors.append(f"{b.name}: {e}")
            return {"items": [asdict(i) for i in items], "errors": errors}
        if op == "attach":
            items, errors = [], []
            for b in self.boxes(account):
                try:
                    items += b.with_attachments(limit=kw.get("limit", 10))
                except Exception as e:
                    errors.append(f"{b.name}: {e}")
            return {"items": [asdict(i) for i in items], "errors": errors}
        if op == "flagged":
            items, errors = [], []
            for b in self.boxes(account):
                try:
                    items += b.flagged(limit=kw.get("limit", 10))
                except Exception as e:
                    errors.append(f"{b.name}: {e}")
            return {"items": [asdict(i) for i in items], "errors": errors}
        if op == "count":
            n, errors = 0, []
            who = str(kw.get("name", "")).lower().replace(" ", "")
            for b in self.boxes(account):
                try:
                    if who:   # 그 사람이 보낸 것 (최근 days 일, 읽은 것도)
                        got = b.recent(limit=400, unread_only=False, days=int(kw.get("days", 14)))
                        n += sum(1 for i in got if who in i.sender.lower().replace(" ", ""))
                    else:
                        n += b.count(unread_only=bool(kw.get("unread_only", True)), days=int(kw.get("days", 7)), today=bool(kw.get("today")))
                except Exception as e:
                    errors.append(f"{b.name}: {e}")
            return {"count": n, "errors": errors}
        if op == "read":
            return self.box(account).read(str(kw["uid"]))
        if op == "attachments":
            return self.box(account).attachments(str(kw["uid"]))
        if op == "sent":
            items, errors = [], []
            for b in self.boxes(account):
                try:
                    items += b.sent(limit=kw.get("limit", 10), days=int(kw.get("days", 7)))
                except Exception as e:
                    errors.append(f"{b.name}: {e}")
            return {"items": [asdict(i) for i in items], "errors": errors}
        if op == "set_seen":
            return self.box(account).set_seen([str(u) for u in kw["uids"]], bool(kw.get("seen", True)))
        if op == "set_flagged":
            return self.box(account).set_flagged([str(u) for u in kw["uids"]], bool(kw.get("on", True)))
        if op == "send":
            return self.box(account).send(kw["to"], kw.get("subject", ""), kw.get("body", ""), kw.get("in_reply_to", ""))
        if op == "new_since_last":
            # 먼저 알려 주기용: 지난번에 본 뒤 새로 온 안 읽은 메일만
            fresh, errors = [], []
            for b in self.boxes(account):
                try:
                    items = b.recent(limit=20, unread_only=True, days=2)
                except Exception as e:
                    errors.append(f"{b.name}: {e}")
                    continue
                seen = self.seen_uids.setdefault(b.name, set())
                first = not seen
                for i in items:
                    if i.uid not in seen:
                        seen.add(i.uid)
                        if not first:
                            fresh.append(asdict(i))
            return {"items": fresh, "errors": errors}
        raise ValueError(f"모르는 메일 일: {op}")
