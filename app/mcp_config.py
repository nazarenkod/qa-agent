"""Подключение внешних систем как MCP-серверов через ADK McpToolset.

- Jira   — Atlassian Remote MCP Server (Cloud) или self-hosted mcp-atlassian (SSE/HTTP);
- GitLab — GitLab MCP server (stdio, например @zereight/mcp-gitlab);
- ТМС    — свой тонкий MCP-сервер tms-mcp/ (stdio, FastMCP).

Каждый toolset включается флагом в .env, чтобы скелет запускался без кредов.
"""
from __future__ import annotations

import os
import sys

from google.adk.tools import McpToolset
from google.adk.tools.mcp_tool import (
    SseConnectionParams,
    StdioConnectionParams,
)
from mcp import StdioServerParameters

from .config import settings


def atlassian_toolset() -> McpToolset | None:
    if not (settings.mcp_atlassian_enabled and settings.mcp_atlassian_url):
        return None
    return McpToolset(
        connection_params=SseConnectionParams(url=settings.mcp_atlassian_url),
        tool_name_prefix="jira",
    )


def gitlab_toolset() -> McpToolset | None:
    if not settings.mcp_gitlab_enabled:
        return None
    return McpToolset(
        connection_params=StdioConnectionParams(
            server_params=StdioServerParameters(
                command=settings.mcp_gitlab_command,
                args=settings.mcp_gitlab_args,
                env={
                    "GITLAB_API_URL": os.getenv("GITLAB_API_URL", ""),
                    "GITLAB_PERSONAL_ACCESS_TOKEN": os.getenv(
                        "GITLAB_PERSONAL_ACCESS_TOKEN", ""
                    ),
                },
            )
        ),
        tool_name_prefix="gitlab",
    )


def tms_toolset() -> McpToolset | None:
    if not settings.mcp_tms_enabled:
        return None
    command = settings.mcp_tms_command
    if command == "python3":
        command = sys.executable  # тот же интерпретатор, что и у агента
    return McpToolset(
        connection_params=StdioConnectionParams(
            server_params=StdioServerParameters(
                command=command,
                args=settings.mcp_tms_args,
                env={
                    "TMS_BASE_URL": os.getenv("TMS_BASE_URL", ""),
                    "TMS_API_TOKEN": os.getenv("TMS_API_TOKEN", ""),
                },
            )
        ),
        tool_name_prefix="tms",
    )


def enabled_toolsets(*names: str) -> list[McpToolset]:
    """Собирает включённые toolset'ы по именам: 'jira', 'gitlab', 'tms'."""
    factories = {"jira": atlassian_toolset, "gitlab": gitlab_toolset, "tms": tms_toolset}
    result = []
    for name in names:
        toolset = factories[name]()
        if toolset is not None:
            result.append(toolset)
    return result
