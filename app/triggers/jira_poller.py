"""Триггер из Jira: поллинг по JQL (этап 2).

Webhook требует публичный endpoint, поэтому для офисной Mac Studio используем
поллинг: раз в N секунд ищем задачи, заасайненные на бота, и ставим их в очередь.

Этап 0: каркас с дедупликацией; сам HTTP-запрос к Jira подключается на этапе 2
(через REST с тем же токеном, что у MCP-сервера, либо отдельным вызовом MCP).
"""
from __future__ import annotations

import asyncio
import logging
import sqlite3

from ..config import settings
from ..task_queue import TaskQueue

logger = logging.getLogger(__name__)


class JiraPoller:
    def __init__(self, queue: TaskQueue):
        self._queue = queue
        self._seen_db = settings.data_dir / "jira_seen.sqlite3"
        with sqlite3.connect(self._seen_db) as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS seen_issues (issue_key TEXT PRIMARY KEY)"
            )

    def _is_new(self, issue_key: str) -> bool:
        with sqlite3.connect(self._seen_db) as conn:
            cur = conn.execute(
                "INSERT OR IGNORE INTO seen_issues (issue_key) VALUES (?)", (issue_key,)
            )
            return cur.rowcount > 0

    async def fetch_assigned_issues(self) -> list[dict]:
        """Этап 2: запрос к Jira по settings.jira_jql. Пока — пусто."""
        return []

    def enqueue_issue(self, issue: dict) -> None:
        issue_key = issue["key"]
        if not self._is_new(issue_key):
            return
        self._queue.enqueue(
            kind="jira_issue",
            payload={
                "text": f"Выполни назначенную на тебя Jira-задачу {issue_key}: "
                        f"{issue.get('summary', '')}",
                "issue_key": issue_key,
            },
            source="jira",
            thread_key=issue_key,
        )
        logger.info("Jira issue %s enqueued", issue_key)

    async def run(self) -> None:
        if not settings.jira_poller_enabled:
            logger.info("Jira poller disabled (QA_AGENT_JIRA_POLLER_ENABLED=0)")
            return
        while True:
            try:
                for issue in await self.fetch_assigned_issues():
                    self.enqueue_issue(issue)
            except Exception:
                logger.exception("Jira poll failed")
            await asyncio.sleep(settings.jira_poll_seconds)
