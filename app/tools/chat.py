"""Google Chat API: ответы в треды и чтение тредов.

Используется сервис-аккаунт Chat app (GOOGLE_APPLICATION_CREDENTIALS).
Импорт googleapiclient — ленивый, чтобы тесты и adk web работали без кредов.
"""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

_CHAT_SCOPE = ["https://www.googleapis.com/auth/chat.bot"]


def _chat_service():
    from google.oauth2 import service_account  # noqa: PLC0415
    from googleapiclient.discovery import build  # noqa: PLC0415
    import os

    creds_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "")
    credentials = service_account.Credentials.from_service_account_file(
        creds_path, scopes=_CHAT_SCOPE
    )
    return build("chat", "v1", credentials=credentials, cache_discovery=False)


def post_message(space: str, text: str, thread: str = "") -> dict:
    """Отправить сообщение в спейс Google Chat (в тред, если он указан).

    Args:
        space: имя спейса, например 'spaces/AAAA1234'.
        text: текст сообщения (поддерживается разметка Chat).
        thread: имя треда 'spaces/AAAA1234/threads/XYZ' — ответ пойдёт в него.

    Returns:
        dict с именем созданного сообщения.
    """
    body: dict = {"text": text}
    kwargs: dict = {}
    if thread:
        body["thread"] = {"name": thread}
        kwargs["messageReplyOption"] = "REPLY_MESSAGE_FALLBACK_TO_NEW_THREAD"
    message = (
        _chat_service()
        .spaces()
        .messages()
        .create(parent=space, body=body, **kwargs)
        .execute()
    )
    return {"status": "ok", "message": message.get("name", "")}


def get_thread_messages(space: str, thread: str, limit: int = 50) -> dict:
    """Прочитать сообщения треда (для задач вида «сделай из этого треда Jira-таску»).

    Args:
        space: имя спейса 'spaces/AAAA1234'.
        thread: имя треда 'spaces/AAAA1234/threads/XYZ'.
        limit: максимум сообщений.

    Returns:
        dict со списком сообщений: автор, текст, время.
    """
    response = (
        _chat_service()
        .spaces()
        .messages()
        .list(parent=space, pageSize=min(limit, 100), filter=f'thread.name = "{thread}"')
        .execute()
    )
    messages = [
        {
            "sender": m.get("sender", {}).get("name", ""),
            "text": m.get("text", ""),
            "createTime": m.get("createTime", ""),
        }
        for m in response.get("messages", [])
    ]
    return {"messages": messages}
