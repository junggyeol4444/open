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
CREATE TABLE IF NOT EXISTS fact_fixes (
    old_id INTEGER PRIMARY KEY,
    new_text TEXT NOT NULL,
    t REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS fact_hidden (
    old_id INTEGER PRIMARY KEY,
    t REAL NOT NULL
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
CREATE TABLE IF NOT EXISTS todos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    t REAL NOT NULL,
    text TEXT NOT NULL,
    due REAL,
    state INTEGER NOT NULL DEFAULT 0,
    done_t REAL
);
CREATE TABLE IF NOT EXISTS reminders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    due REAL NOT NULL,
    text TEXT NOT NULL,
    done INTEGER NOT NULL DEFAULT 0
);
"""


_VIS = "id NOT IN (SELECT old_id FROM fact_fixes) AND id NOT IN (SELECT old_id FROM fact_hidden)"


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

    def between(self, t0: float, t1: float, kinds: tuple = ("user", "assistant"), limit: int = 400) -> list[Episode]:
        """t0 이상 t1 미만 일화 (오래된 순)."""
        q = ",".join("?" * len(kinds))
        rows = self.db.execute(f"SELECT {self._COLS} FROM episodes WHERE t>=? AND t<? AND kind IN ({q}) ORDER BY id LIMIT ?",
                               (t0, t1, *kinds, limit)).fetchall()
        return [self._row(r) for r in rows]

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

    def compact(self) -> None:
        """기억은 지우지 않고, SQLite 파일 안의 빈 자리만 정리한다 (정결 님 결정: 지우지 말 것)."""
        self.vacuum()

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
            # 숨긴(잊은) 기억을 다시 기억하라고 하면 다시 보이게 함
            row = self.db.execute("SELECT id FROM long_term WHERE text=? AND id IN (SELECT old_id FROM fact_hidden)", (text,)).fetchone()
            if row is None:
                return False
            self.db.execute("DELETE FROM fact_hidden WHERE old_id=?", (row[0],))
            self.db.commit()
            return True

    def facts(self, query: str | None = None, k: int = 5) -> list[str]:
        rows = self.db.execute("SELECT id, text FROM long_term WHERE id NOT IN (SELECT old_id FROM fact_fixes) AND id NOT IN (SELECT old_id FROM fact_hidden) ORDER BY id DESC").fetchall()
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

    def fact_rows(self, query: str | None = None, limit: int = 30) -> list[tuple[int, float, str]]:
        """(id, 시각, 글) 고쳐서 바뀐 것은 뺌, 최근 것부터. query 가 있으면 그 말이 들어간 것만."""
        sql = "SELECT id, t, text FROM long_term WHERE id NOT IN (SELECT old_id FROM fact_fixes) AND id NOT IN (SELECT old_id FROM fact_hidden)"
        args: tuple = ()
        if query:
            sql += " AND text LIKE ?"
            args = (f"%{query}%",)
        return self.db.execute(sql + " ORDER BY id DESC LIMIT ?", (*args, limit)).fetchall()

    def fix_fact(self, old_id: int, new_text: str) -> bool:
        """기억 고치기: 예전 기억은 지우지 않고 '고쳐짐' 표시만 하고(fact_fixes), 새 기억을 넣는다."""
        new_text = new_text.strip()
        row = self.db.execute("SELECT text FROM long_term WHERE id=? AND id NOT IN (SELECT old_id FROM fact_fixes) AND id NOT IN (SELECT old_id FROM fact_hidden)", (old_id,)).fetchone()
        if row is None or not new_text:
            return False
        self.db.execute("INSERT OR REPLACE INTO fact_fixes(old_id,new_text,t) VALUES(?,?,?)", (old_id, new_text, time.time()))
        self.db.commit()
        if not self.remember_fact(new_text):   # 같은 글이 이미 있으면 그걸 씀
            self.db.execute("DELETE FROM fact_fixes WHERE old_id IN (SELECT id FROM long_term WHERE text=?)", (new_text,))
            self.db.commit()
        return True

    def fixed_facts(self, limit: int = 10) -> list[tuple[str, str, float]]:
        """(예전 기억, 고친 기억, 고친 때) 최근 것부터."""
        return self.db.execute("SELECT l.text, f.new_text, f.t FROM fact_fixes f JOIN long_term l ON l.id=f.old_id ORDER BY f.t DESC LIMIT ?",
                               (limit,)).fetchall()

    def hide_fact(self, fact_id: int, t: float | None = None) -> bool:
        """잊기: 기억을 지우지 않고 숨김(fact_hidden). 숨긴 기억은 대답·기억 파일에 쓰지 않음."""
        row = self.db.execute("SELECT id FROM long_term WHERE id=? AND " + _VIS, (fact_id,)).fetchone()
        if row is None:
            return False
        self.db.execute("INSERT OR REPLACE INTO fact_hidden(old_id,t) VALUES(?,?)", (fact_id, t or time.time()))
        self.db.commit()
        return True

    def unhide_fact(self, fact_id: int) -> bool:
        cur = self.db.execute("DELETE FROM fact_hidden WHERE old_id=?", (fact_id,))
        self.db.commit()
        return cur.rowcount > 0

    def hidden_facts(self, limit: int = 30) -> list[tuple[int, float, str]]:
        """(id, 숨긴 때, 글) 최근에 숨긴 것부터."""
        return self.db.execute("SELECT l.id, h.t, l.text FROM fact_hidden h JOIN long_term l ON l.id=h.old_id ORDER BY h.t DESC, h.old_id DESC LIMIT ?",
                               (limit,)).fetchall()

    def forget_fact(self, text_part: str) -> int:
        """그 말이 들어간 기억을 숨김 (지우지 않음). 숨긴 개수."""
        ids = [i for i, _t, _x in self.fact_rows(text_part, 1_000_000)]
        now = time.time()
        return sum(self.hide_fact(i, now) for i in ids)

    def forget_fact_exact(self, text: str) -> bool:
        row = self.db.execute("SELECT id FROM long_term WHERE text=?", (text,)).fetchone()
        return bool(row) and self.hide_fact(row[0])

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
            self.last_fired = (rows[-1][1], time.time())   # 알림 미루기에서 씀
        return [(i, t) for i, t in rows]

    last_fired = None   # (바로 앞에 울린 알림 글, 울린 때)

    def pending_reminders(self) -> list[tuple[int, float, str]]:
        """아직 안 울린 알림·타이머 전부 (id, 울릴 때, 글)."""
        return self.db.execute("SELECT id, due, text FROM reminders WHERE done=0 ORDER BY due").fetchall()

    def cancel_reminder(self, rid: int) -> bool:
        cur = self.db.execute("UPDATE reminders SET done=2 WHERE id=? AND done=0", (rid,))  # 지우지 않고 '끔' 표시
        self.db.commit()
        return cur.rowcount > 0

    def upcoming_reminders(self, until: float, now: float | None = None) -> list[tuple[float, str]]:
        """아직 안 알린 알림 중 until 전까지 (상황 보고용, 알림 상태는 안 바꿈)."""
        now = time.time() if now is None else now
        return self.db.execute("SELECT due, text FROM reminders WHERE done=0 AND due>? AND due<=? ORDER BY due",
                               (now, until)).fetchall()

    # --- 할 일 목록 (지우지 않음: 끝냄 1, 뺌 2 로 표시만) -------------------------
    def add_todo(self, text: str, due: float | None = None) -> int:
        cur = self.db.execute("INSERT INTO todos(t,text,due) VALUES(?,?,?)", (time.time(), text, due))
        self.db.commit()
        return int(cur.lastrowid)

    def todos(self, state: int = 0) -> list[tuple[int, str, float | None, float]]:
        """(id, 글, 기한, 만든 때). 기한 있는 것 먼저, 그다음 만든 순서."""
        return self.db.execute("SELECT id, text, due, t FROM todos WHERE state=? ORDER BY due IS NULL, due, id",
                               (state,)).fetchall()

    def set_todo_due(self, todo_id: int, due: float | None) -> bool:
        cur = self.db.execute("UPDATE todos SET due=? WHERE id=? AND state=0", (due, todo_id))
        self.db.commit()
        return cur.rowcount > 0

    def set_todo(self, todo_id: int, state: int) -> bool:
        cur = self.db.execute("UPDATE todos SET state=?, done_t=? WHERE id=? AND state=0", (state, time.time(), todo_id))
        self.db.commit()
        return cur.rowcount > 0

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
