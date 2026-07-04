"""Триггер из Google Chat: pull-подписка Pub/Sub.

Chat app настраивается с типом подключения Pub/Sub (см. deploy/setup.md) —
Google публикует события в топик, мы забираем их pull-ом: публичный URL
для офисной Mac Studio не нужен.
"""
from __future__ import annotations

import json
import logging
from concurrent.futures import Future

from ..config import settings
from ..task_queue import TaskQueue

logger = logging.getLogger(__name__)


def _extract_task(event: dict) -> dict | None:
    """Достаёт из события Chat команду для агента (MESSAGE-события)."""
    if event.get("type") != "MESSAGE":
        return None
    message = event.get("message", {})
    text = (message.get("argumentText") or message.get("text") or "").strip()
    if not text:
        return None
    return {
        "text": text,
        "space": event.get("space", {}).get("name", ""),
        "thread": message.get("thread", {}).get("name", ""),
        "sender": message.get("sender", {}).get("displayName", ""),
    }


def start_chat_listener(queue: TaskQueue) -> Future | None:
    """Запускает фоновый pull-listener. Возвращает future подписки (для cancel)."""
    if not settings.chat_enabled:
        logger.info("Chat trigger disabled (QA_AGENT_CHAT_ENABLED=0)")
        return None

    from google.cloud import pubsub_v1  # noqa: PLC0415 — ленивый импорт

    subscriber = pubsub_v1.SubscriberClient()
    subscription = subscriber.subscription_path(
        settings.pubsub_project, settings.pubsub_subscription
    )

    def _callback(message: "pubsub_v1.subscriber.message.Message") -> None:
        try:
            event = json.loads(message.data.decode("utf-8"))
            payload = _extract_task(event)
            if payload:
                task_id = queue.enqueue(
                    kind="chat_message",
                    payload=payload,
                    source="chat",
                    thread_key=payload["thread"] or payload["space"],
                )
                logger.info("Chat message enqueued as task %s", task_id)
        except Exception:
            logger.exception("Failed to handle chat event")
        finally:
            message.ack()  # не ретраим бесконечно: ошибки видны в логах

    future = subscriber.subscribe(subscription, callback=_callback)
    logger.info("Chat listener started on %s", subscription)
    return future
