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
CREATE TABLE IF NOT EXISTS vectors (
    owner TEXT NOT NULL,
    ref_id INTEGER NOT NULL,
    vec BLOB NOT NULL,
    PRIMARY KEY(owner, ref_id)
);
CREATE TABLE IF NOT EXISTS schedules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    text TEXT NOT NULL,
    every TEXT NOT NULL,
    next_due REAL NOT NULL,
    active INTEGER NOT NULL DEFAULT 1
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
        self.embedder = None  # (texts, query) -> list[np.ndarray]. 없으면 단어 겹침 검색만.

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
        """비슷한 일화 찾기. 단어 겹침 + (임베딩 부품이 있으면) 뜻 비슷함을 더해서 고른다.

        단어 겹침은 최근 scan개 안에서, 뜻 검색은 벡터가 저장된 모든 일화에서 찾는다.
        """
        scores: dict[int, float] = {}
        if tokens(query):
            rows = self.db.execute("SELECT id, context, action FROM episodes ORDER BY id DESC LIMIT ?", (scan,)).fetchall()
            for i, c, a in rows:
                s = overlap(query, c + " " + a)
                if s > 0:
                    scores[i] = s
        for i, sim in self._vector_hits("ep", query, k * 4):
            if sim >= 0.35:
                scores[i] = scores.get(i, 0.0) + sim
        if not scores:
            return []
        eps = [e for e in (self.get(i) for i in scores) if e is not None]
        eps.sort(key=lambda e: -(scores[e.id] + 0.1 * e.importance))
        return eps[:k]

    # --- 뜻으로 찾기 (벡터) -------------------------------------------------
    def _embed(self, texts: list[str], query: bool = False):
        if self.embedder is None or not texts:
            return None
        try:
            return self.embedder(texts, query)
        except Exception:
            return None

    def _vector_hits(self, owner: str, query: str, k: int) -> list[tuple[int, float]]:
        import numpy as np

        from jarvis.parts.embed import from_int8

        rows = self.db.execute("SELECT ref_id, vec FROM vectors WHERE owner=?", (owner,)).fetchall()
        if not rows:
            return []
        qv = self._embed([query], query=True)
        if not qv:
            return []
        q = qv[0]
        mat = np.stack([from_int8(v) for _, v in rows])
        if mat.shape[1] != q.shape[0]:
            return []
        sims = mat @ q
        top = np.argsort(-sims)[:k]
        return [(int(rows[i][0]), float(sims[i])) for i in top]

    def embed_pending(self, limit: int = 256) -> int:
        """아직 벡터가 없는 사실·대화·행동에 벡터를 붙인다 (수면 때 몰아서)."""
        from jarvis.parts.embed import to_int8

        if self.embedder is None:
            return 0
        done = 0
        facts = self.db.execute(
            "SELECT id, text FROM long_term WHERE id NOT IN (SELECT ref_id FROM vectors WHERE owner='fact') LIMIT ?", (limit,)
        ).fetchall()
        eps = self.db.execute(
            "SELECT id, context FROM episodes WHERE kind IN ('user','fact','action','lesson') "
            "AND id NOT IN (SELECT ref_id FROM vectors WHERE owner='ep') ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        for owner, rows in (("fact", facts), ("ep", eps)):
            for start in range(0, len(rows), 32):
                chunk = rows[start:start + 32]
                vecs = self._embed([t for _, t in chunk])
                if not vecs:
                    return done
                self.db.executemany(
                    "INSERT OR REPLACE INTO vectors(owner, ref_id, vec) VALUES(?,?,?)",
                    [(owner, i, to_int8(v)) for (i, _), v in zip(chunk, vecs)],
                )
                done += len(chunk)
        self.db.commit()
        return done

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
        self.db.execute("DELETE FROM vectors WHERE owner='ep' AND ref_id NOT IN (SELECT id FROM episodes)")
        self.db.commit()
        return cur.rowcount

    # --- 용량 ------------------------------------------------------------
    def size_mb(self) -> float:
        import os

        return os.path.getsize(self.path) / 1e6 if os.path.exists(self.path) else 0.0

    def compact(self, max_mb: float) -> int:
        """용량 한도를 넘으면 가장 덜 중요하고 오래된 정리된 일화부터 지우고 파일을 줄인다.

        사실(장기 기억), 교훈, 기술은 지우지 않는다. 지운 일화 수를 돌려준다.
        """
        removed = 0
        if max_mb > 0 and self.size_mb() > max_mb:
            total = self.count()
            # 파일 크기가 일화 수에 비례한다고 보고, 넘친 비율만큼(+5%) 지운다
            n = int(total * (1 - max_mb / self.size_mb()) + total * 0.05)
            cur = self.db.execute(
                "DELETE FROM episodes WHERE id IN (SELECT id FROM episodes WHERE consolidated=1 AND kind NOT IN ('fact','lesson') "
                "ORDER BY importance ASC, id ASC LIMIT ?)", (max(1, n),)
            )
            removed = cur.rowcount
            self.db.execute("DELETE FROM vectors WHERE owner='ep' AND ref_id NOT IN (SELECT id FROM episodes)")
            self.db.commit()
        self.vacuum()
        return removed

    def vacuum(self) -> None:
        """지운 자리를 실제로 비워서 파일 크기를 줄인다 (SQLite VACUUM)."""
        self.db.commit()
        self.db.execute("VACUUM")

    def count(self) -> int:
        return int(self.db.execute("SELECT COUNT(*) FROM episodes").fetchone()[0])

    # --- 장기 기억 (사실 줄) -----------------------------------------------
    def remember_fact(self, text: str, source_episode: int | None = None) -> bool:
        text = text.strip()
        if not text:
            return False
        try:
            cur = self.db.execute(
                "INSERT INTO long_term(t,text,source_episode) VALUES(?,?,?)", (time.time(), text, source_episode)
            )
            self.db.commit()
            vec = self._embed([text])
            if vec:
                from jarvis.parts.embed import to_int8

                self.db.execute("INSERT OR REPLACE INTO vectors VALUES('fact',?,?)", (cur.lastrowid, to_int8(vec[0])))
                self.db.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def facts(self, query: str | None = None, k: int = 5) -> list[str]:
        rows = self.db.execute("SELECT id, text FROM long_term ORDER BY id DESC").fetchall()
        if query is None:
            return [t for _, t in rows[:k]]
        score = {i: overlap(query, t) for i, t in rows}
        for i, sim in self._vector_hits("fact", query, k * 3):
            if sim >= 0.35:
                score[i] = score.get(i, 0.0) + sim
        text_of = dict(rows)
        hits = [(i, text_of[i]) for i, s in sorted(score.items(), key=lambda x: -x[1]) if s > 0 and i in text_of][:k]
        if hits:
            self.db.executemany("UPDATE long_term SET uses=uses+1 WHERE id=?", [(i,) for i, _ in hits])
            self.db.commit()
        return [t for _, t in hits]

    def forget_fact(self, text_part: str) -> int:
        cur = self.db.execute("DELETE FROM long_term WHERE text LIKE ?", (f"%{text_part}%",))
        self.db.execute("DELETE FROM vectors WHERE owner='fact' AND ref_id NOT IN (SELECT id FROM long_term)")
        self.db.commit()
        return cur.rowcount

    def forget_fact_exact(self, text: str) -> bool:
        cur = self.db.execute("DELETE FROM long_term WHERE text=?", (text,))
        self.db.execute("DELETE FROM vectors WHERE owner='fact' AND ref_id NOT IN (SELECT id FROM long_term)")
        self.db.commit()
        return cur.rowcount > 0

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

    # --- 반복 예약 (매일·매주·몇 분마다) ---------------------------------------
    def add_schedule(self, kind: str, text: str, every: str, next_due: float) -> int:
        """kind: remind(알려 주기) | task(그 일을 자비스가 함). every: schedule.py 형식."""
        cur = self.db.execute(
            "INSERT INTO schedules(kind,text,every,next_due) VALUES(?,?,?,?)", (kind, text, every, next_due)
        )
        self.db.commit()
        return int(cur.lastrowid)

    def schedules(self) -> list[tuple[int, str, str, str, float]]:
        return self.db.execute(
            "SELECT id, kind, text, every, next_due FROM schedules WHERE active=1 ORDER BY next_due"
        ).fetchall()

    def due_schedules(self, now: float) -> list[tuple[int, str, str, str, float]]:
        return self.db.execute(
            "SELECT id, kind, text, every, next_due FROM schedules WHERE active=1 AND next_due<=?", (now,)
        ).fetchall()

    def move_schedule(self, sid: int, next_due: float) -> None:
        self.db.execute("UPDATE schedules SET next_due=? WHERE id=?", (next_due, sid))
        self.db.commit()

    def stop_schedule(self, sid: int) -> bool:
        cur = self.db.execute("UPDATE schedules SET active=0 WHERE id=?", (sid,))
        self.db.commit()
        return cur.rowcount > 0

    def close(self) -> None:
        self.db.close()
