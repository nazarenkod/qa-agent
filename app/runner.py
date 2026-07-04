"""Запуск агентской сети для одной задачи из очереди."""
from __future__ import annotations

import logging

from google.adk.runners import Runner
from google.adk.sessions import DatabaseSessionService
from google.genai import types

from .agents import root_agent
from .config import settings
from .task_queue import Task

logger = logging.getLogger(__name__)

APP_NAME = "qa-agent"

_session_service: DatabaseSessionService | None = None
_runner: Runner | None = None


def get_runner() -> Runner:
    global _runner, _session_service
    if _runner is None:
        _session_service = DatabaseSessionService(db_url=settings.sessions_db_url)
        _runner = Runner(
            app_name=APP_NAME,
            agent=root_agent,
            session_service=_session_service,
            auto_create_session=True,
        )
    return _runner


def _task_to_prompt(task: Task) -> str:
    """Собирает промпт из задачи очереди, добавляя контекст источника."""
    text = task.payload.get("text", "")
    context_lines = [f"Источник задачи: {task.source}."]
    if task.source == "chat":
        space = task.payload.get("space", "")
        thread = task.payload.get("thread", "")
        sender = task.payload.get("sender", "")
        context_lines.append(
            f"Google Chat: space={space}, thread={thread}, отправитель={sender}. "
            "Если нужно читать тред — используй эти координаты."
        )
    elif task.source == "jira":
        context_lines.append(f"Jira issue: {task.payload.get('issue_key', '')}")
    elif task.source == "scheduler":
        context_lines.append("Это регулярная задача по расписанию.")
    return "\n".join(context_lines) + f"\n\nКоманда: {text}"


async def run_task(task: Task) -> str:
    """Прогоняет задачу через оркестратор, возвращает финальный текст ответа."""
    runner = get_runner()
    session_id = task.thread_key or f"{task.source}-{task.id}"
    user_id = task.payload.get("sender", task.source)

    message = types.Content(role="user", parts=[types.Part(text=_task_to_prompt(task))])
    final_text = ""
    async for event in runner.run_async(
        user_id=user_id, session_id=session_id, new_message=message
    ):
        if event.is_final_response() and event.content and event.content.parts:
            final_text = "".join(p.text or "" for p in event.content.parts)
    return final_text
