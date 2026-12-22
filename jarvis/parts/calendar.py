"""일정 부품: 여러 서비스의 일정을 한 곳에서 보고, 추가하고, 지운다.

- 네이버 캘린더 : CalDAV (caldav.calendar.naver.com, 네이버 2단계 인증의 애플리케이션 비밀번호)
- iCloud 캘린더 : CalDAV (caldav.icloud.com, 앱 암호)
- 그 밖의 CalDAV: 주소·아이디·비밀번호 (Nextcloud, Synology, Radicale 등)
- 구글 캘린더   : 구글 로그인으로 보기·추가·지우기 (Calendar API v3)
                  또는 '비공개 iCal 주소'만 넣으면 보기만 (구글 안내: 그 주소는 읽기 전용)
- Outlook 일정  : 마이크로소프트 로그인 (Graph API calendarView, /me/events)
- 일정 주소(.ics): 보기만 (어느 서비스든 공개·비공개 iCal 주소)

caldav(Apache-2.0 선택), icalendar(BSD-2), recurring-ical-events(LGPL-3.0, 반복 일정 펼치기) 를 설치해서 부른다.
"""

from __future__ import annotations

import json
import logging
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from datetime import date, datetime, time as dtime, timedelta, timezone

from jarvis.core.part import Kind, Needs, Part

log = logging.getLogger(__name__)

PROVIDERS = {
    "naver": {"label": "네이버 캘린더", "type": "caldav", "url": "https://caldav.calendar.naver.com",
              "help": "네이버 2단계 인증을 켜고 '애플리케이션 비밀번호'를 만들어 넣으세요. 아이디는 네이버 아이디."},
    "icloud": {"label": "iCloud 캘린더", "type": "caldav", "url": "https://caldav.icloud.com/",
               "help": "appleid.apple.com > 앱 암호에서 만든 암호를 넣으세요. 아이디는 애플 계정 이메일."},
    "caldav": {"label": "그 밖의 CalDAV", "type": "caldav", "url": "", "help": "서버 주소, 아이디, 비밀번호를 넣으세요."},
    "google": {"label": "구글 캘린더 (보기·추가)", "type": "google", "url": "",
               "help": "구글 클라우드에서 Calendar API 를 켜고 '데스크톱 앱' OAuth 클라이언트 JSON 을 받아 경로를 넣으세요."},
    "google_ics": {"label": "구글 캘린더 (보기만, 비공개 주소)", "type": "ics", "url": "",
                   "help": "구글 캘린더 > 설정 > 내 캘린더 > 캘린더 통합 > 'iCal 형식의 비공개 주소'를 붙여 넣으세요."},
    "outlook": {"label": "Outlook 일정", "type": "microsoft", "url": "",
                "help": "마이크로소프트 로그인으로 연결해요 (메일과 같은 앱 등록을 써도 돼요)."},
    "ics": {"label": "일정 주소(.ics, 보기만)", "type": "ics", "url": "", "help": "iCal(.ics) 주소를 붙여 넣으세요."},
}

LOCAL_TZ = datetime.now().astimezone().tzinfo


def _local(dt) -> datetime:
    if isinstance(dt, datetime):
        return dt.astimezone(LOCAL_TZ) if dt.tzinfo else dt.replace(tzinfo=LOCAL_TZ)
    return datetime.combine(dt, dtime(0, 0), LOCAL_TZ)


@dataclass
class Event:
    account: str
    id: str
    title: str
    start: str      # 내 PC 시간대 ISO
    end: str
    all_day: bool = False
    location: str = ""

    def line(self) -> str:
        s = datetime.fromisoformat(self.start)
        e = datetime.fromisoformat(self.end)
        from jarvis.mind.when import ko_day

        when = ko_day(s) + (" 하루 종일" if self.all_day else f" {s:%H:%M}~{e:%H:%M}")
        return f"{when} {self.title}" + (f" @{self.location}" if self.location else "")


def _from_vevent(acc: str, comp, uid_fallback: str = "") -> Event:
    s = comp.get("dtstart").dt
    e_raw = comp.get("dtend")
    all_day = not isinstance(s, datetime)
    if e_raw is not None:
        e = e_raw.dt
    elif comp.get("duration") is not None:
        e = s + comp.get("duration").dt
    else:
        e = s + (timedelta(days=1) if all_day else timedelta(hours=1))
    return Event(acc, str(comp.get("uid", uid_fallback)), str(comp.get("summary", "(제목 없음)")),
                 _local(s).isoformat(), _local(e).isoformat(), all_day, str(comp.get("location", "") or ""))


def _http_json(url: str, token: str, method: str = "GET", body=None, headers=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    h = {"Authorization": f"Bearer {token}", "Content-Type": "application/json", **(headers or {})}
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read()
    return json.loads(raw) if raw else None


class _Backend:
    writable = True

    def __init__(self, acc: dict, store) -> None:
        self.acc, self.store = acc, store

    @property
    def name(self) -> str:
        return self.acc["id"]


class CalDavBackend(_Backend):
    def _cals(self):
        import caldav

        url = self.acc.get("url") or PROVIDERS.get(self.acc.get("provider", ""), {}).get("url", "")
        client = caldav.DAVClient(url=url, username=self.acc.get("username"), password=self.store.get(f"calendar:{self.name}"), timeout=30)
        principal = client.principal()
        cals = principal.calendars()
        want = self.acc.get("calendars") or []
        if want:
            cals = [c for c in cals if (c.get_display_name() or "") in want]
        return cals

    def events(self, start: datetime, end: datetime) -> list[Event]:
        out = []
        for cal in self._cals():
            for ev in cal.search(event=True, start=start, end=end, expand=True):
                comp = ev.get_icalendar_component()
                out.append(_from_vevent(self.name, comp, str(ev.url)))
        return out

    def add(self, title: str, start: datetime, end: datetime, location: str = "") -> Event:
        cals = self._cals()
        if not cals:
            raise RuntimeError(f"{self.name}: 캘린더를 못 찾았어요")
        cal = next((c for c in cals if (c.get_display_name() or "") == self.acc.get("default_calendar")), cals[0])
        kw = {"dtstart": start, "dtend": end, "summary": title}
        if location:
            kw["location"] = location
        ev = cal.add_event(**kw) if hasattr(cal, "add_event") else cal.save_event(**kw)
        return _from_vevent(self.name, ev.get_icalendar_component())

    def delete(self, event_id: str) -> None:
        for cal in self._cals():
            try:
                cal.event_by_uid(event_id).delete()
                return
            except Exception:
                continue
        raise RuntimeError(f"{self.name}: 그 일정을 못 찾았어요")

    def move(self, event_id: str, start: datetime, end: datetime) -> None:
        """시각 옮기기: 일정의 DTSTART/DTEND 를 바꿔 save() (caldav 안내서의 edit_icalendar_instance 방식).
        반복 일정은 하나만 옮길지 전체를 옮길지 정해야 해서 옮기지 않음."""
        for cal in self._cals():
            try:
                ev = cal.event_by_uid(event_id)
            except Exception:
                continue

            def _set(comp):
                if comp.get("rrule") is not None or comp.get("recurrence-id") is not None:
                    raise RuntimeError("반복 일정은 옮기지 않아요 (캘린더 앱에서 옮겨 주세요)")
                for key, val in (("dtstart", start), ("dtend", end)):
                    if key in comp:
                        del comp[key]
                    comp.add(key, val)
                if "duration" in comp:
                    del comp["duration"]

            if hasattr(ev, "edit_icalendar_instance"):
                with ev.edit_icalendar_instance() as ical:
                    _set(next(c for c in ical.subcomponents if c.name == "VEVENT"))
            else:   # caldav 1.x
                _set(ev.icalendar_component)
            ev.save()
            return
        raise RuntimeError(f"{self.name}: 그 일정을 못 찾았어요")


class IcsBackend(_Backend):
    writable = False

    def events(self, start: datetime, end: datetime) -> list[Event]:
        import icalendar

        url = self.store.get(f"calendar:{self.name}") or self.acc.get("url", "")
        req = urllib.request.Request(url, headers={"User-Agent": "jarvis-calendar"})
        with urllib.request.urlopen(req, timeout=30) as r:
            cal = icalendar.Calendar.from_ical(r.read())
        try:
            import recurring_ical_events

            comps = recurring_ical_events.of(cal).between(start, end)
        except ImportError:  # 반복 일정을 펼치지 못하면 한 번짜리만
            comps = [c for c in cal.walk("VEVENT") if start <= _local(c.get("dtstart").dt) < end]
        return [_from_vevent(self.name, c) for c in comps]


class GoogleBackend(_Backend):
    BASE = "https://www.googleapis.com/calendar/v3/calendars/"

    def _token(self) -> str:
        from jarvis.connect.oauth import GOOGLE_CALENDAR, GoogleAuth

        return GoogleAuth(self.store, self.name).token(GOOGLE_CALENDAR)

    def _cal(self) -> str:
        return urllib.parse.quote(self.acc.get("calendar_id", "primary"), safe="")

    def events(self, start: datetime, end: datetime) -> list[Event]:
        q = urllib.parse.urlencode({"timeMin": start.isoformat(), "timeMax": end.isoformat(), "singleEvents": "true",
                                    "orderBy": "startTime", "maxResults": 250})
        data = _http_json(f"{self.BASE}{self._cal()}/events?{q}", self._token())
        out = []
        for it in data.get("items", []):
            s, e = it.get("start", {}), it.get("end", {})
            all_day = "date" in s
            sv = date.fromisoformat(s["date"]) if all_day else datetime.fromisoformat(s["dateTime"])
            ev = date.fromisoformat(e["date"]) if all_day else datetime.fromisoformat(e["dateTime"])
            out.append(Event(self.name, it["id"], it.get("summary", "(제목 없음)"), _local(sv).isoformat(), _local(ev).isoformat(),
                             all_day, it.get("location", "")))
        return out

    def add(self, title, start, end, location=""):
        body = {"summary": title, "start": {"dateTime": start.isoformat()}, "end": {"dateTime": end.isoformat()}}
        if location:
            body["location"] = location
        it = _http_json(f"{self.BASE}{self._cal()}/events", self._token(), "POST", body)
        return Event(self.name, it["id"], title, start.isoformat(), end.isoformat(), False, location)

    def delete(self, event_id: str) -> None:
        _http_json(f"{self.BASE}{self._cal()}/events/{urllib.parse.quote(event_id, safe='')}", self._token(), "DELETE")

    def move(self, event_id: str, start: datetime, end: datetime) -> None:
        # Events: patch (PATCH .../calendars/calendarId/events/eventId), 보낸 칸만 바뀜
        body = {"start": {"dateTime": start.isoformat()}, "end": {"dateTime": end.isoformat()}}
        _http_json(f"{self.BASE}{self._cal()}/events/{urllib.parse.quote(event_id, safe='')}", self._token(), "PATCH", body)


class MicrosoftBackend(_Backend):
    BASE = "https://graph.microsoft.com/v1.0/me"

    def _token(self) -> str:
        from jarvis.connect.oauth import MS_CALENDAR, MicrosoftAuth

        return MicrosoftAuth(self.store, self.acc.get("login", self.name), self.acc["client_id"]).token(MS_CALENDAR)

    def events(self, start, end):
        q = urllib.parse.urlencode({"startDateTime": start.isoformat(), "endDateTime": end.isoformat(), "$top": 200})
        tok, out, url = self._token(), [], f"{self.BASE}/calendar/calendarView?{q}"
        while url:
            data = _http_json(url, tok, headers={"Prefer": 'outlook.timezone="UTC"'})
            for it in data.get("value", []):
                s = datetime.fromisoformat(it["start"]["dateTime"][:19]).replace(tzinfo=timezone.utc)
                e = datetime.fromisoformat(it["end"]["dateTime"][:19]).replace(tzinfo=timezone.utc)
                out.append(Event(self.name, it["id"], it.get("subject", "(제목 없음)"), _local(s).isoformat(), _local(e).isoformat(),
                                 bool(it.get("isAllDay")), (it.get("location") or {}).get("displayName", "")))
            url = data.get("@odata.nextLink")
        return out

    def add(self, title, start, end, location=""):
        fmt = lambda d: {"dateTime": d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"), "timeZone": "UTC"}
        body = {"subject": title, "start": fmt(start), "end": fmt(end)}
        if location:
            body["location"] = {"displayName": location}
        it = _http_json(f"{self.BASE}/events", self._token(), "POST", body)
        return Event(self.name, it["id"], title, start.isoformat(), end.isoformat(), False, location)

    def delete(self, event_id):
        _http_json(f"{self.BASE}/events/{urllib.parse.quote(event_id, safe='')}", self._token(), "DELETE")

    def move(self, event_id, start, end):
        # Update event (PATCH /me/events/{id}), Calendars.ReadWrite, 시각은 UTC 로 보냄
        fmt = lambda d: {"dateTime": d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"), "timeZone": "UTC"}
        _http_json(f"{self.BASE}/events/{urllib.parse.quote(event_id, safe='')}", self._token(), "PATCH",
                   {"start": fmt(start), "end": fmt(end)})


BACKENDS = {"caldav": CalDavBackend, "ics": IcsBackend, "google": GoogleBackend, "microsoft": MicrosoftBackend}


def backend_for(acc: dict, store) -> _Backend:
    t = acc.get("type") or PROVIDERS.get(acc.get("provider", ""), {}).get("type", "caldav")
    return BACKENDS[t](acc, store)


class CalendarHub(Part):
    kind = Kind.CALENDAR
    name = "calendar-hub"
    needs = Needs(40, 0)
    source = "caldav, icalendar, recurring-ical-events, Google Calendar API v3, Microsoft Graph"
    license = "Apache-2.0(caldav 선택), BSD-2(icalendar), LGPL-3.0(recurring-ical-events)"

    def __init__(self, config, accounts=None, store=None) -> None:
        super().__init__(config)
        from jarvis.connect.accounts import Accounts
        from jarvis.connect.secrets import SecretStore

        self.accounts = accounts or Accounts(config.data_dir)
        self.store = store or SecretStore(config.data_dir)
        self.reminded: set = set()

    def available(self) -> bool:
        return bool(self.accounts.list("calendar"))

    def backends(self, account: str = "") -> list[_Backend]:
        return [backend_for(a, self.store) for a in self.accounts.list("calendar")
                if not account or account in (a["id"], a.get("provider", ""))]

    def _call(self, op: str = "events", account: str = "", **kw):
        if op == "events":
            start = _local(kw.get("start") or datetime.now())
            end = _local(kw.get("end") or start + timedelta(days=1))
            evs, errors = [], []
            for b in self.backends(account):
                try:
                    evs += b.events(start, end)
                except Exception as e:
                    errors.append(f"{b.name}: {e}")
            evs.sort(key=lambda e: e.start)
            return {"items": [asdict(e) for e in evs], "errors": errors}
        if op == "add":
            bs = [b for b in self.backends(account) if b.writable]
            if not bs:
                raise RuntimeError("일정을 추가할 수 있는 캘린더가 없어요 (일정 주소는 보기만 돼요)")
            ev = bs[0].add(kw["title"], _local(kw["start"]), _local(kw["end"]), kw.get("location", ""))
            return asdict(ev)
        if op == "delete":
            bs = self.backends(account)
            for b in bs:
                if b.writable:
                    b.delete(kw["event_id"])
                    return True
            raise RuntimeError("지울 수 있는 캘린더가 없어요")
        if op == "move":
            for b in self.backends(account):
                if b.writable and hasattr(b, "move"):
                    b.move(kw["event_id"], _local(kw["start"]), _local(kw["end"]))
                    return True
            raise RuntimeError("일정을 옮길 수 있는 캘린더가 없어요 (일정 주소는 보기만 돼요)")
        if op == "upcoming":
            # 먼저 알려 주기: minutes 안에 시작하는 일정 중 아직 안 알린 것
            now = datetime.now(LOCAL_TZ)
            got = self._call(op="events", start=now, end=now + timedelta(minutes=kw.get("minutes", 15)))
            fresh = []
            for e in got["items"]:
                key = (e["account"], e["id"], e["start"])
                if e["all_day"] or key in self.reminded:
                    continue
                self.reminded.add(key)
                fresh.append(e)
            return {"items": fresh, "errors": got["errors"]}
        raise ValueError(f"모르는 일정 일: {op}")
