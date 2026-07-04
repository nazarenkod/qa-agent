"""Конфигурация qa-agent: всё берётся из окружения (.env), значения по умолчанию
позволяют запустить скелет локально без GCP/Jira/GitLab.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, "1" if default else "0").strip() in ("1", "true", "yes", "on")


def _split_args(value: str) -> list[str]:
    return [a for a in (part.strip() for part in value.split(",")) if a]


@dataclass(frozen=True)
class Settings:
    # Модели
    model_pro: str = os.getenv("QA_AGENT_MODEL_PRO", "gemini-3-pro-preview")
    model_flash: str = os.getenv("QA_AGENT_MODEL_FLASH", "gemini-3-flash-preview")

    # Хранилище
    data_dir: Path = Path(os.getenv("QA_AGENT_DATA_DIR", "./data")).expanduser()

    # Google Chat через Pub/Sub
    chat_enabled: bool = _bool("QA_AGENT_CHAT_ENABLED")
    pubsub_project: str = os.getenv("QA_AGENT_PUBSUB_PROJECT", "")
    pubsub_subscription: str = os.getenv("QA_AGENT_PUBSUB_SUBSCRIPTION", "qa-agent-chat-sub")

    # Jira poller
    jira_poller_enabled: bool = _bool("QA_AGENT_JIRA_POLLER_ENABLED")
    jira_jql: str = os.getenv(
        "QA_AGENT_JIRA_JQL", 'assignee = qa-agent-bot AND status = "To Do"'
    )
    jira_poll_seconds: int = int(os.getenv("QA_AGENT_JIRA_POLL_SECONDS", "90"))

    # MCP: Atlassian (Jira)
    mcp_atlassian_enabled: bool = _bool("QA_AGENT_MCP_ATLASSIAN_ENABLED")
    mcp_atlassian_url: str = os.getenv("QA_AGENT_MCP_ATLASSIAN_URL", "")

    # MCP: GitLab
    mcp_gitlab_enabled: bool = _bool("QA_AGENT_MCP_GITLAB_ENABLED")
    mcp_gitlab_command: str = os.getenv("QA_AGENT_MCP_GITLAB_COMMAND", "npx")
    mcp_gitlab_args: list[str] = field(
        default_factory=lambda: _split_args(
            os.getenv("QA_AGENT_MCP_GITLAB_ARGS", "-y,@zereight/mcp-gitlab")
        )
    )

    # MCP: ТМС (свой сервер)
    mcp_tms_enabled: bool = _bool("QA_AGENT_MCP_TMS_ENABLED", default=True)
    mcp_tms_command: str = os.getenv("QA_AGENT_MCP_TMS_COMMAND", "python3")
    mcp_tms_args: list[str] = field(
        default_factory=lambda: _split_args(
            os.getenv("QA_AGENT_MCP_TMS_ARGS", "tms-mcp/server.py")
        )
    )

    # test runner (этап 3)
    tests_repo_dir: Path = Path(os.getenv("QA_AGENT_TESTS_REPO_DIR", "~/autotests")).expanduser()
    maven_bin: str = os.getenv("QA_AGENT_MAVEN_BIN", "mvn")
    appium_url: str = os.getenv("QA_AGENT_APPIUM_URL", "http://127.0.0.1:4723")

    timezone: str = os.getenv("QA_AGENT_TIMEZONE", "Europe/Amsterdam")

    @property
    def queue_db(self) -> Path:
        return self.data_dir / "queue.sqlite3"

    @property
    def memory_db(self) -> Path:
        return self.data_dir / "memory.sqlite3"

    @property
    def scheduler_db(self) -> Path:
        return self.data_dir / "scheduler.sqlite3"

    @property
    def sessions_db_url(self) -> str:
        return f"sqlite:///{self.data_dir / 'sessions.sqlite3'}"


settings = Settings()
settings.data_dir.mkdir(parents=True, exist_ok=True)
