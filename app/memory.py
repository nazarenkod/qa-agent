"""Обучение на ошибках: персистентное хранилище «уроков» (lessons learned).

Источники уроков:
- auto  — aqa_codegen после успешной починки упавшего теста формулирует, что
          именно было не так и какое исправление сработало;
- human — фидбек из чата («это неправильно, надо ...»).

Перед выполнением задачи агент вызывает recall() по тегам (экран, платформа,
тип задачи) и подмешивает найденные уроки в промпт.
"""
from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS lessons (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    agent TEXT NOT NULL,            -- какой агент усвоил урок
    lesson TEXT NOT NULL,           -- формулировка урока
    tags TEXT NOT NULL DEFAULT '',  -- через запятую: 'ios,login,locator'
    source TEXT NOT NULL DEFAULT 'auto',  -- auto | human
    created_at REAL NOT NULL
);
"""


@dataclass
class Lesson:
    id: int
    agent: str
    lesson: str
    tags: list[str]
    source: str


class LessonStore:
    def __init__(self, db_path: Path | str):
        self._db_path = str(db_path)
        with self._conn() as conn:
            conn.executescript(_SCHEMA)

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def record(self, agent: str, lesson: str, tags: list[str] | None = None,
               source: str = "auto") -> int:
        norm_tags = ",".join(sorted({t.strip().lower() for t in (tags or []) if t.strip()}))
        with self._conn() as conn:
            cur = conn.execute(
                "INSERT INTO lessons (agent, lesson, tags, source, created_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (agent, lesson.strip(), norm_tags, source, time.time()),
            )
            return int(cur.lastrowid)

    def recall(self, agent: str | None = None, tags: list[str] | None = None,
               limit: int = 10) -> list[Lesson]:
        """Уроки, у которых есть пересечение по тегам (или все уроки агента,
        если теги не заданы). Ранжирование: больше совпавших тегов → свежее."""
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM lessons" + (" WHERE agent = ?" if agent else ""),
                (agent,) if agent else (),
            ).fetchall()

        wanted = {t.strip().lower() for t in (tags or []) if t.strip()}
        scored: list[tuple[int, float, Lesson]] = []
        for row in rows:
            row_tags = [t for t in row["tags"].split(",") if t]
            overlap = len(wanted & set(row_tags)) if wanted else 0
            if wanted and overlap == 0:
                continue
            scored.append(
                (
                    overlap,
                    row["created_at"],
                    Lesson(
                        id=row["id"], agent=row["agent"], lesson=row["lesson"],
                        tags=row_tags, source=row["source"],
                    ),
                )
            )
        scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [lesson for _, _, lesson in scored[:limit]]
