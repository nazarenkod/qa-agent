"""Entrypoint qa-agent: поднимает все триггеры и воркер очереди.

Запуск: python -m app.main  (на Mac Studio — как launchd-сервис, см. deploy/).
"""
from __future__ import annotations

import asyncio
import logging

from .config import settings
from .task_queue import Task, TaskQueue
from .tools import chat as chat_tools
from .tools.scheduler import start_scheduler
from .triggers.chat_pubsub import start_chat_listener
from .triggers.jira_poller import JiraPoller

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s"
)
logger = logging.getLogger("qa-agent")

_POLL_INTERVAL_SECONDS = 2


def _deliver_result(task: Task, text: str) -> None:
    """Доставляет результат туда, откуда пришла задача."""
    if not text:
        text = "Задача выполнена, но агент не вернул текстовый ответ."
    if task.source in ("chat", "scheduler") and task.payload.get("space"):
        chat_tools.post_message(
            space=task.payload["space"], text=text, thread=task.payload.get("thread", "")
        )
    else:
        # jira: агент сам комментирует задачу через jira-тулы; сюда попадает только лог
        logger.info("Task %s result: %s", task.id, text[:500])


async def worker_loop(queue: TaskQueue) -> None:
    """Один воркер: симуляторы и Maven — общий ресурс, прогоны сериализуем."""
    from .runner import run_task  # ленивый импорт: тянет ADK/genai

    logger.info("Worker started")
    while True:
        task = queue.claim_next()
        if task is None:
            await asyncio.sleep(_POLL_INTERVAL_SECONDS)
            continue
        logger.info("Task %s started (%s from %s)", task.id, task.kind, task.source)
        try:
            result = await run_task(task)
            queue.complete(task.id, result)
            _deliver_result(task, result)
            logger.info("Task %s done", task.id)
        except Exception as exc:
            logger.exception("Task %s failed", task.id)
            queue.fail(task.id, str(exc))
            try:
                _deliver_result(task, f"⚠️ Не смог выполнить задачу: {exc}")
            except Exception:
                logger.exception("Failed to deliver error for task %s", task.id)


async def main() -> None:
    queue = TaskQueue(settings.queue_db)
    logger.info("Queue at %s (%s pending)", settings.queue_db, queue.pending_count())

    start_scheduler()
    chat_future = start_chat_listener(queue)
    poller = JiraPoller(queue)

    try:
        await asyncio.gather(worker_loop(queue), poller.run())
    finally:
        if chat_future is not None:
            chat_future.cancel()


if __name__ == "__main__":
    asyncio.run(main())
