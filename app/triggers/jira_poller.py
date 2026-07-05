"""Триггер из Jira: поллинг по JQL.

Webhook требует публичный endpoint, поэтому для офисной Mac Studio используем
поллинг: раз в N секунд ищем задачи, заасайненные на бота, и ставим новые в очередь.

Auth: JIRA_BASE_URL + JIRA_API_TOKEN (+ JIRA_EMAIL для Jira Cloud basic auth;
без email токен уходит как Bearer — вариант Data Center/Server PAT).
"""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
import sqlite3
import urllib.parse
import urllib.request

from ..config import settings
from ..task_queue import TaskQueue

logger = logging.getLogger(__name__)


def _auth_header() -> str:
    token = os.getenv("JIRA_API_TOKEN", "")
    email = os.getenv("JIRA_EMAIL", "")
    if email:  # Jira Cloud: basic email:api_token
        raw = base64.b64encode(f"{email}:{token}".encode()).decode()
        return f"Basic {raw}"
    return f"Bearer {token}"  # Data Center / Server: PAT


class JiraPoller:
    def __init__(self, queue: TaskQueue):
        self._queue = queue
        self._base_url = os.getenv("JIRA_BASE_URL", "").rstrip("/")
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
        """Ищет задачи по settings.jira_jql через Jira REST search."""
        if not self._base_url:
            logger.warning("JIRA_BASE_URL не задан — поллер вхолостую")
            return []
        query = urllib.parse.urlencode(
            {"jql": settings.jira_jql, "fields": "summary", "maxResults": 20}
        )
        request = urllib.request.Request(
            f"{self._base_url}/rest/api/2/search?{query}",
            headers={"Authorization": _auth_header(), "Accept": "application/json"},
        )

        def _do_request() -> list[dict]:
            with urllib.request.urlopen(request, timeout=30) as response:
                data = json.loads(response.read().decode("utf-8"))
            return [
                {"key": issue["key"],
                 "summary": issue.get("fields", {}).get("summary", "")}
                for issue in data.get("issues", [])
            ]

        return await asyncio.to_thread(_do_request)

    def enqueue_issue(self, issue: dict) -> None:
        issue_key = issue["key"]
        if not self._is_new(issue_key):
            return
        self._queue.enqueue(
            kind="jira_issue",
            payload={
                "text": f"Выполни назначенную на тебя Jira-задачу {issue_key}: "
                        f"{issue.get('summary', '')}. Прочитай задачу целиком через "
                        "jira-тулы, выполни и отчитайся комментарием в задаче.",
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
        logger.info("Jira poller started: every %ss, JQL: %s",
                    settings.jira_poll_seconds, settings.jira_jql)
        while True:
            try:
                for issue in await self.fetch_assigned_issues():
                    self.enqueue_issue(issue)
            except Exception:
                logger.exception("Jira poll failed")
            await asyncio.sleep(settings.jira_poll_seconds)
