"""Function tools для обучения на ошибках (см. app/memory.py)."""
from __future__ import annotations

from ..config import settings
from ..memory import LessonStore

_store: LessonStore | None = None


def _get_store() -> LessonStore:
    global _store
    if _store is None:
        _store = LessonStore(settings.memory_db)
    return _store


def record_lesson(agent: str, lesson: str, tags: list[str], source: str = "auto") -> dict:
    """Записать усвоенный урок, чтобы не повторять ошибку в будущем.

    Args:
        agent: имя агента, усвоившего урок (например 'aqa_codegen').
        lesson: краткая формулировка: что было не так и что сработало.
        tags: теги для поиска: платформа, экран, тип ошибки (например ['ios', 'login', 'locator']).
        source: 'auto' — вывод самого агента, 'human' — фидбек человека из чата.

    Returns:
        dict со статусом и id созданного урока.
    """
    lesson_id = _get_store().record(agent=agent, lesson=lesson, tags=tags, source=source)
    return {"status": "ok", "lesson_id": lesson_id}


def recall_lessons(agent: str, tags: list[str], limit: int = 10) -> dict:
    """Найти прошлые уроки, релевантные текущей задаче. Вызывай ПЕРЕД началом работы.

    Args:
        agent: имя агента (например 'aqa_codegen'); пустая строка — уроки всех агентов.
        tags: теги текущей задачи (платформа, экран, тип задачи).
        limit: максимум уроков.

    Returns:
        dict со списком уроков (текст, теги, источник).
    """
    lessons = _get_store().recall(agent=agent or None, tags=tags, limit=limit)
    return {
        "lessons": [
            {"lesson": l.lesson, "tags": l.tags, "source": l.source} for l in lessons
        ]
    }
