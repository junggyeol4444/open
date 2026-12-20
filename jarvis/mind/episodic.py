"""빠른 기억 (해마 역할).

겪은 일 하나하나를 학습 없이 바로 SQLite에 기록한다.
- 무엇을 보고 들었는지(context), 무엇을 했는지(action), 결과 예상(predicted)과 실제(actual)
- 예상이 얼마나 틀렸는지(error)와 중요도(importance) -> 수면 때 다시 볼 순서를 정함

장기 기억(long_term)은 OpenClaw의 MEMORY.md 방식을 따라
사람이 읽을 수 있는 짧은 사실 줄로 둔다. 수면 때 중요한 일화가 여기로 올라간다.
"""

from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

from jarvis.mind.text import overlap, tokens


@dataclass
class Episode:
    id: int
    t: float
    kind: str
    context: str
    action: str
    predicted: float | None
    actual: float | None
    error: float
    importance: float
    consolidated: bool
    replays: int
    meta: dict


_SCHEMA = """
CREATE TABLE IF NOT EXISTS episodes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    t REAL NOT NULL,
    kind TEXT NOT NULL,
    context TEXT NOT NULL,
    action TEXT NOT NULL DEFAULT '',
    predicted REAL,
    actual REAL,
    error REAL NOT NULL DEFAULT 0,
    importance REAL NOT NULL DEFAULT 0,
    consolidated INTEGER NOT NULL DEFAULT 0,
    replays INTEGER NOT NULL DEFAULT 0,
    meta TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS ep_cons ON episodes(consolidated, importance);
CREATE TABLE IF NOT EXISTS long_term (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    t REAL NOT NULL,
    text TEXT NOT NULL UNIQUE,
    source_episode INTEGER,
    uses INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS reminders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    due REAL NOT NULL,
    text TEXT NOT NULL,
    done INTEGER NOT NULL DEFAULT 0
);
"""


class EpisodicMemory:
    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        self.db = sqlite3.connect(self.path, check_same_thread=False)
        self.db.executescript(_SCHEMA)
        self.db.commit()

    # --- 기록 ------------------------------------------------------------
    def add(
        self,
        kind: str,
        context: str,
        action: str = "",
        predicted: float | None = None,
        actual: float | None = None,
        error: float = 0.0,
        importance: float = 0.0,
        meta: dict | None = None,
    ) -> int:
        cur = self.db.execute(
            "INSERT INTO episodes(t,kind,context,action,predicted,actual,error,importance,meta)"
            " VALUES(?,?,?,?,?,?,?,?,?)",
            (time.time(), kind, context, action, predicted, actual, error, importance, json.dumps(meta or {}, ensure_ascii=False)),
        )
        self.db.commit()
        return int(cur.lastrowid)

    def update_outcome(self, episode_id: int, actual: float, error: float, importance: float) -> None:
        self.db.execute(
            "UPDATE episodes SET actual=?, error=?, importance=MAX(importance, ?), consolidated=0 WHERE id=?",
            (actual, error, importance, episode_id),
        )
        self.db.commit()

    # --- 꺼내기 ----------------------------------------------------------
    def _row(self, r) -> Episode:
        return Episode(
            id=r[0], t=r[1], kind=r[2], context=r[3], action=r[4], predicted=r[5], actual=r[6],
            error=r[7], importance=r[8], consolidated=bool(r[9]), replays=r[10], meta=json.loads(r[11]),
        )

    _COLS = "id,t,kind,context,action,predicted,actual,error,importance,consolidated,replays,meta"

    def get(self, episode_id: int) -> Episode | None:
        r = self.db.execute(f"SELECT {self._COLS} FROM episodes WHERE id=?", (episode_id,)).fetchone()
        return self._row(r) if r else None

    def recent(self, n: int = 20, kind: str | None = None) -> list[Episode]:
        if kind:
            rows = self.db.execute(
                f"SELECT {self._COLS} FROM episodes WHERE kind=? ORDER BY id DESC LIMIT ?", (kind, n)
            ).fetchall()
        else:
            rows = self.db.execute(f"SELECT {self._COLS} FROM episodes ORDER BY id DESC LIMIT ?", (n,)).fetchall()
        return [self._row(r) for r in rows]

    def search(self, query: str, k: int = 5, scan: int = 2000) -> list[Episode]:
        """비슷한 일화 찾기. 최근 scan개 안에서 글 겹침으로 고른다 (작은 PC용으로 가볍게)."""
        q = set(tokens(query))
        if not q:
            return []
        rows = self.db.execute(f"SELECT {self._COLS} FROM episodes ORDER BY id DESC LIMIT ?", (scan,)).fetchall()
        scored = []
        for r in rows:
            ep = self._row(r)
            s = overlap(query, ep.context + " " + ep.action)
            if s > 0:
                scored.append((s + 0.1 * ep.importance, ep))
        scored.sort(key=lambda x: -x[0])
        return [ep for _, ep in scored[:k]]

    def similar_count(self, query: str, threshold: float = 0.5, scan: int = 500) -> int:
        """비슷한 일을 몇 번 겪었는지 -> 새로움(novelty) 계산에 씀."""
        rows = self.db.execute("SELECT context, action FROM episodes ORDER BY id DESC LIMIT ?", (scan,)).fetchall()
        return sum(1 for c, a in rows if overlap(query, c + " " + a) >= threshold)

    def unconsolidated(self, n: int) -> list[Episode]:
        rows = self.db.execute(
            f"SELECT {self._COLS} FROM episodes WHERE consolidated=0 ORDER BY importance DESC, id DESC LIMIT ?", (n,)
        ).fetchall()
        return [self._row(r) for r in rows]

    def old_sample(self, n: int) -> list[Episode]:
        rows = self.db.execute(
            f"SELECT {self._COLS} FROM episodes WHERE consolidated=1 ORDER BY RANDOM() LIMIT ?", (n,)
        ).fetchall()
        return [self._row(r) for r in rows]

    def mark_replayed(self, ids: list[int]) -> None:
        self.db.executemany("UPDATE episodes SET consolidated=1, replays=replays+1 WHERE id=?", [(i,) for i in ids])
        self.db.commit()

    def forget_old(self, days: float, max_importance: float) -> int:
        """오래되고 덜 중요한, 이미 정리된 일화는 지운다 (기억 압축)."""
        cut = time.time() - days * 86400
        cur = self.db.execute(
            "DELETE FROM episodes WHERE consolidated=1 AND t<? AND importance<?", (cut, max_importance)
        )
        self.db.commit()
        return cur.rowcount

    def count(self) -> int:
        return int(self.db.execute("SELECT COUNT(*) FROM episodes").fetchone()[0])

    # --- 장기 기억 (사실 줄) -----------------------------------------------
    def remember_fact(self, text: str, source_episode: int | None = None) -> bool:
        text = text.strip()
        if not text:
            return False
        try:
            self.db.execute(
                "INSERT INTO long_term(t,text,source_episode) VALUES(?,?,?)", (time.time(), text, source_episode)
            )
            self.db.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def facts(self, query: str | None = None, k: int = 5) -> list[str]:
        rows = self.db.execute("SELECT id, text FROM long_term ORDER BY id DESC").fetchall()
        if query is None:
            return [t for _, t in rows[:k]]
        scored = sorted(((overlap(query, t), i, t) for i, t in rows), key=lambda x: -x[0])
        hits = [(i, t) for s, i, t in scored if s > 0][:k]
        if hits:
            self.db.executemany("UPDATE long_term SET uses=uses+1 WHERE id=?", [(i,) for i, _ in hits])
            self.db.commit()
        return [t for _, t in hits]

    def forget_fact(self, text_part: str) -> int:
        cur = self.db.execute("DELETE FROM long_term WHERE text LIKE ?", (f"%{text_part}%",))
        self.db.commit()
        return cur.rowcount

    # --- 알림 ------------------------------------------------------------
    def add_reminder(self, due: float, text: str) -> int:
        cur = self.db.execute("INSERT INTO reminders(due,text) VALUES(?,?)", (due, text))
        self.db.commit()
        return int(cur.lastrowid)

    def due_reminders(self, now: float | None = None) -> list[tuple[int, str]]:
        now = time.time() if now is None else now
        rows = self.db.execute("SELECT id, text FROM reminders WHERE done=0 AND due<=?", (now,)).fetchall()
        if rows:
            self.db.executemany("UPDATE reminders SET done=1 WHERE id=?", [(i,) for i, _ in rows])
            self.db.commit()
        return [(i, t) for i, t in rows]

    def close(self) -> None:
        self.db.close()
