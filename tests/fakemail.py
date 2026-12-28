"""시험용 메일 부품: 진짜 MailHub 와 같은 꼴로 답함 (accounts, recent, search, from, count, read, set_seen, send)."""
from jarvis.core.part import Kind, Needs, Part


class RMail(Part):
    kind = Kind.MAIL
    name = "rmail"
    needs = Needs(1, 0)

    def __init__(self, mails=None):
        super().__init__(None)
        self.mails = mails or [
            {"account": "naver", "uid": "11", "sender": "김팀장 <kim@corp.example>", "subject": "회의 시간 변경", "date": "12-23 09:00", "seen": False,
             "text": "내일 회의는 3시로 바꿉니다.", "reply_to": ""},
            {"account": "naver", "uid": "12", "sender": "쿠팡 <no-reply@coupang.example>", "subject": "주문하신 상품이 출발했어요", "date": "12-23 08:00", "seen": False,
             "text": "배송 출발", "reply_to": ""},
            {"account": "naver", "uid": "13", "sender": "엄마 <mom@family.example>", "subject": "저녁", "date": "12-22 18:00", "seen": True,
             "text": "저녁 먹고 와", "reply_to": ""},
        ]
        self.sent, self.seen_calls = [], []

    def _items(self, rows):
        return {"items": [{k: m[k] for k in ("account", "uid", "sender", "subject", "date", "seen")} for m in rows], "errors": []}

    def _call(self, op="recent", account="", **kw):
        if op == "accounts":
            return [{"id": "naver", "kind": "mail"}]
        if op == "recent":
            rows = [m for m in self.mails if not (kw.get("unread_only", True) and m["seen"])]
            return self._items(rows[: kw.get("limit", 10)])
        if op == "search":
            q = str(kw.get("query", ""))
            return self._items([m for m in self.mails if q and (q in m["subject"] or q in m["text"])])
        if op == "from":
            who = str(kw.get("name", "")).replace(" ", "").lower()
            return self._items([m for m in self.mails if who and who in m["sender"].replace(" ", "").lower()])
        if op == "flagged":
            return self._items([])
        if op == "attach":
            return self._items([m for m in self.mails if m.get("files")])
        if op == "count":
            return {"count": sum(1 for m in self.mails if not m["seen"]), "errors": []}
        if op == "read":
            m = next(x for x in self.mails if x["uid"] == str(kw["uid"]))
            return {"from": m["sender"], "subject": m["subject"], "text": m["text"], "reply_to": m["reply_to"], "message_id": f"<{m['uid']}@x>",
                    "attachments": [], "date": m["date"]}
        if op == "set_flagged":
            self.flag_calls = getattr(self, "flag_calls", []) + [(tuple(kw["uids"]), kw.get("on", True))]
            return sum(1 for m in self.mails if m["uid"] in kw["uids"])
        if op == "set_seen":
            self.seen_calls.append((tuple(kw["uids"]), kw.get("seen", True)))
            n = 0
            for m in self.mails:
                if m["uid"] in kw["uids"]:
                    m["seen"] = bool(kw.get("seen", True))
                    n += 1
            return n
        if op == "send":
            self.sent.append({"account": account, **{k: kw.get(k) for k in ("to", "subject", "body", "in_reply_to")}})
            return True
        if op == "sent":
            return {"items": [], "errors": []}
        if op == "attachments":
            return []
        raise ValueError(op)
