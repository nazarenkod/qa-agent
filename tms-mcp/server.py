"""MCP-сервер для самописного ТМС (FastMCP, stdio).

Пока API-контракт ТМС не подключён, работает мок-бэкенд в памяти — этого
достаточно для отладки агентов через adk web. Подключение реального ТМС:
реализовать методы RealTmsBackend по REST вашего ТМС (TMS_BASE_URL/TMS_API_TOKEN).

Сервер переиспользуемый: его можно подключить к любому MCP-клиенту
(Gemini CLI, IDE и т.п.), не только к qa-agent.
"""
from __future__ import annotations

import itertools
import os
from typing import Any

from fastmcp import FastMCP

mcp = FastMCP("tms")


class MockTmsBackend:
    """Мок в памяти: чтобы агентов можно было гонять без реального ТМС."""

    def __init__(self) -> None:
        self._ids = itertools.count(1000)
        self._cases: dict[str, dict[str, Any]] = {}
        # немного данных для отладки
        self.create_case(
            title="Логин: успешная авторизация по email",
            preconditions="Установлено приложение, есть аккаунт",
            steps=[
                {"step": "Открыть приложение", "expected": "Экран логина"},
                {"step": "Ввести валидные email/пароль и нажать «Войти»",
                 "expected": "Открывается главный экран"},
            ],
            priority="high",
            module="auth",
        )

    def search_cases(self, query: str, module: str) -> list[dict]:
        result = []
        for case in self._cases.values():
            if module and case["module"] != module:
                continue
            if query and query.lower() not in case["title"].lower():
                continue
            result.append({"id": case["id"], "title": case["title"],
                           "module": case["module"], "priority": case["priority"]})
        return result

    def get_case(self, case_id: str) -> dict | None:
        return self._cases.get(case_id)

    def create_case(self, title: str, preconditions: str, steps: list[dict],
                    priority: str, module: str) -> dict:
        case_id = f"TMS-{next(self._ids)}"
        case = {
            "id": case_id, "title": title, "preconditions": preconditions,
            "steps": steps, "priority": priority, "module": module,
        }
        self._cases[case_id] = case
        return case

    def update_case(self, case_id: str, fields: dict) -> dict | None:
        case = self._cases.get(case_id)
        if case is None:
            return None
        case.update({k: v for k, v in fields.items() if k != "id"})
        return case


_backend = MockTmsBackend()
_IS_MOCK = not os.getenv("TMS_BASE_URL")


@mcp.tool()
def search_cases(query: str = "", module: str = "") -> dict:
    """Поиск тест-кейсов в ТМС по подстроке названия и/или модулю."""
    cases = _backend.search_cases(query, module)
    return {"cases": cases, "mock": _IS_MOCK}


@mcp.tool()
def get_case(case_id: str) -> dict:
    """Получить тест-кейс целиком по ID (например 'TMS-1000')."""
    case = _backend.get_case(case_id)
    if case is None:
        return {"error": f"Кейс {case_id} не найден", "mock": _IS_MOCK}
    return {**case, "mock": _IS_MOCK}


@mcp.tool()
def create_case(title: str, preconditions: str, steps: list[dict],
                priority: str = "medium", module: str = "") -> dict:
    """Создать тест-кейс.

    steps — список шагов вида {"step": "...", "expected": "..."}.
    priority — low | medium | high | critical.
    """
    case = _backend.create_case(title, preconditions, steps, priority, module)
    return {**case, "mock": _IS_MOCK}


@mcp.tool()
def update_case(case_id: str, fields: dict) -> dict:
    """Обновить поля существующего кейса (title, steps, priority, module...)."""
    case = _backend.update_case(case_id, fields)
    if case is None:
        return {"error": f"Кейс {case_id} не найден", "mock": _IS_MOCK}
    return {**case, "mock": _IS_MOCK}


if __name__ == "__main__":
    mcp.run()  # stdio
