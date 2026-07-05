"""Корневой агент-оркестратор и вся агентская сеть.

Точка входа для ADK Runner и `adk web`: root_agent.
"""
from __future__ import annotations

from google.adk.agents import LlmAgent
from google.adk.tools import FunctionTool

from ..config import settings
from ..mcp_config import enabled_toolsets
from ..tools import chat as chat_tools
from ..tools import memory_tools
from ..tools import scheduler as scheduler_tools
from ..tools import test_runner
from ..tools import tmid as tmid_tools
from ..tools import workspace
from .prompt_loader import load_prompt

_memory = [
    FunctionTool(memory_tools.recall_lessons),
    FunctionTool(memory_tools.record_lesson),
]

_repo_read = [
    FunctionTool(workspace.read_repo_file),
    FunctionTool(workspace.list_repo_files),
    FunctionTool(workspace.search_repo_code),
]

_tmid = [
    FunctionTool(tmid_tools.build_tmid_index),
    FunctionTool(tmid_tools.find_test_by_tmid),
]

test_designer = LlmAgent(
    name="test_designer",
    model=settings.model_pro,
    description="Проектирует ручные тест-кейсы по Jira-задаче и сохраняет их в ТМС.",
    instruction=load_prompt("test_designer"),
    tools=[*_memory, *enabled_toolsets("jira", "tms")],
)

aqa_codegen = LlmAgent(
    name="aqa_codegen",
    model=settings.model_pro,
    description=(
        "Пишет автотест (Appium/Kotlin/Selenide) по кейсу из ТМС, запускает его, "
        "итеративно чинит до зелёного и открывает MR в GitLab."
    ),
    instruction=load_prompt("aqa_codegen"),
    tools=[
        *_memory,
        *_repo_read,
        FunctionTool(workspace.get_project_rules),
        FunctionTool(workspace.write_repo_file),
        FunctionTool(workspace.git_status),
        FunctionTool(workspace.git_create_branch_commit_push),
        FunctionTool(tmid_tools.find_test_by_tmid),
        FunctionTool(test_runner.run_tests),
        *enabled_toolsets("tms", "gitlab"),
    ],
)

coverage_analyst = LlmAgent(
    name="coverage_analyst",
    model=settings.model_pro,
    description="Анализирует покрытие блока автотестами и сверяет ТМС с кодом.",
    instruction=load_prompt("coverage_analyst"),
    tools=[*_memory, *_repo_read, *_tmid, *enabled_toolsets("tms", "gitlab")],
)

consistency_checker = LlmAgent(
    name="consistency_checker",
    model=settings.model_pro,
    description="Проверяет соответствие описания кейса в ТМС коду автотеста.",
    instruction=load_prompt("consistency_checker"),
    tools=[*_memory, *_repo_read, *_tmid, *enabled_toolsets("tms", "gitlab")],
)

task_manager = LlmAgent(
    name="task_manager",
    model=settings.model_flash,
    description="Создаёт Jira-задачи из тредов Google Chat и управляет расписанием.",
    instruction=load_prompt("task_manager"),
    tools=[
        *_memory,
        FunctionTool(chat_tools.get_thread_messages),
        FunctionTool(scheduler_tools.schedule_task),
        FunctionTool(scheduler_tools.list_schedules),
        FunctionTool(scheduler_tools.delete_schedule),
        *enabled_toolsets("jira"),
    ],
)

root_agent = LlmAgent(
    name="qa_orchestrator",
    model=settings.model_flash,
    description="Senior mobile QA: принимает команды из Chat/Jira/расписания и маршрутизирует их.",
    instruction=load_prompt("orchestrator"),
    sub_agents=[test_designer, aqa_codegen, coverage_analyst, consistency_checker, task_manager],
)
