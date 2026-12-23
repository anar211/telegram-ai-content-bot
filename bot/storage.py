"""SQLite storage for chat history, post drafts and autopost schedules."""
from __future__ import annotations

import sqlite3
import threading
from dataclasses import dataclass
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, role TEXT NOT NULL,
    content TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_messages_user ON messages(user_id, id);
CREATE TABLE IF NOT EXISTS drafts (
    id INTEGER PRIMARY KEY, author_id INTEGER NOT NULL, topic TEXT NOT NULL,
    text TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'draft',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS schedules (
    id INTEGER PRIMARY KEY, author_id INTEGER NOT NULL, hhmm TEXT NOT NULL,
    topic TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1
);
"""


@dataclass
class Draft:
    id: int
    author_id: int
    topic: str
    text: str
    status: str


@dataclass
class Schedule:
    id: int
    author_id: int
    hhmm: str
    topic: str


class Storage:
    def __init__(self, path: str | Path):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._con = sqlite3.connect(str(path), check_same_thread=False)
        self._lock = threading.Lock()
        self._con.executescript(SCHEMA)

    def _exec(self, sql: str, args: tuple = ()) -> sqlite3.Cursor:
        with self._lock:
            cur = self._con.execute(sql, args)
            self._con.commit()
            return cur

    # chat history
    def add_message(self, user_id: int, role: str, content: str) -> None:
        self._exec("INSERT INTO messages(user_id, role, content) VALUES (?,?,?)",
                   (user_id, role, content))

    def history(self, user_id: int, turns: int) -> list[dict[str, str]]:
        rows = self._exec("SELECT role, content FROM messages WHERE user_id=? "
                          "ORDER BY id DESC LIMIT ?", (user_id, turns * 2)).fetchall()
        msgs = [{"role": r, "content": c} for r, c in reversed(rows)]
        while msgs and msgs[0]["role"] != "user":  # history must start with a user turn
            msgs.pop(0)
        return msgs

    def clear_history(self, user_id: int) -> None:
        self._exec("DELETE FROM messages WHERE user_id=?", (user_id,))

    # drafts
    def save_draft(self, author_id: int, topic: str, text: str) -> int:
        return self._exec("INSERT INTO drafts(author_id, topic, text) VALUES (?,?,?)",
                          (author_id, topic, text)).lastrowid

    def get_draft(self, draft_id: int) -> Draft | None:
        row = self._exec("SELECT id, author_id, topic, text, status FROM drafts WHERE id=?",
                         (draft_id,)).fetchone()
        return Draft(*row) if row else None

    def set_draft_status(self, draft_id: int, status: str) -> None:
        self._exec("UPDATE drafts SET status=? WHERE id=?", (status, draft_id))

    # schedules
    def add_schedule(self, author_id: int, hhmm: str, topic: str) -> int:
        return self._exec("INSERT INTO schedules(author_id, hhmm, topic) VALUES (?,?,?)",
                          (author_id, hhmm, topic)).lastrowid

    def schedules(self) -> list[Schedule]:
        rows = self._exec("SELECT id, author_id, hhmm, topic FROM schedules WHERE active=1 "
                          "ORDER BY hhmm").fetchall()
        return [Schedule(*r) for r in rows]

    def remove_schedule(self, schedule_id: int) -> bool:
        return self._exec("UPDATE schedules SET active=0 WHERE id=? AND active=1",
                          (schedule_id,)).rowcount > 0
