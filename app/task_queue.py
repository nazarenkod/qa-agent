"""SQLite-очередь задач агента.

Задачи попадают сюда из трёх источников (Google Chat, Jira-поллер, планировщик)
и разбираются одним asyncio-воркером: симуляторы на Mac Studio — общий ресурс,
поэтому прогоны сериализуются.
"""
from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

_SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,             -- chat_message | jira_issue | scheduled
    payload TEXT NOT NULL,          -- JSON: текст команды, thread, issue key и т.п.
    source TEXT NOT NULL,           -- chat | jira | scheduler
    thread_key TEXT,                -- ключ треда Chat / issue key — куда отвечать
    status TEXT NOT NULL DEFAULT 'queued',  -- queued | running | done | failed
    result TEXT,
    error TEXT,
    created_at REAL NOT NULL,
    started_at REAL,
    finished_at REAL
);
CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
"""


@dataclass
class Task:
    id: int
    kind: str
    payload: dict[str, Any]
    source: str
    thread_key: Optional[str]
    status: str


class TaskQueue:
    def __init__(self, db_path: Path | str):
        self._db_path = str(db_path)
        with self._conn() as conn:
            conn.executescript(_SCHEMA)

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def enqueue(
        self,
        kind: str,
        payload: dict[str, Any],
        source: str,
        thread_key: str | None = None,
    ) -> int:
        with self._conn() as conn:
            cur = conn.execute(
                "INSERT INTO tasks (kind, payload, source, thread_key, created_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (kind, json.dumps(payload, ensure_ascii=False), source, thread_key, time.time()),
            )
            return int(cur.lastrowid)

    def claim_next(self) -> Optional[Task]:
        """Атомарно забирает самую старую queued-задачу в статус running."""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT id FROM tasks WHERE status = 'queued' ORDER BY id LIMIT 1"
            ).fetchone()
            if row is None:
                return None
            cur = conn.execute(
                "UPDATE tasks SET status = 'running', started_at = ?"
                " WHERE id = ? AND status = 'queued'",
                (time.time(), row["id"]),
            )
            if cur.rowcount == 0:  # кто-то успел раньше
                return None
            claimed = conn.execute(
                "SELECT * FROM tasks WHERE id = ?", (row["id"],)
            ).fetchone()
            return Task(
                id=claimed["id"],
                kind=claimed["kind"],
                payload=json.loads(claimed["payload"]),
                source=claimed["source"],
                thread_key=claimed["thread_key"],
                status=claimed["status"],
            )

    def get(self, task_id: int) -> Optional[Task]:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if row is None:
            return None
        return Task(
            id=row["id"],
            kind=row["kind"],
            payload=json.loads(row["payload"]),
            source=row["source"],
            thread_key=row["thread_key"],
            status=row["status"],
        )

    def complete(self, task_id: int, result: str) -> None:
        with self._conn() as conn:
            conn.execute(
                "UPDATE tasks SET status = 'done', result = ?, finished_at = ? WHERE id = ?",
                (result, time.time(), task_id),
            )

    def fail(self, task_id: int, error: str) -> None:
        with self._conn() as conn:
            conn.execute(
                "UPDATE tasks SET status = 'failed', error = ?, finished_at = ? WHERE id = ?",
                (error, time.time(), task_id),
            )

    def pending_count(self) -> int:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS c FROM tasks WHERE status IN ('queued', 'running')"
            ).fetchone()
            return int(row["c"])
