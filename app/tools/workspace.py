"""Работа с локальным чекаутом репозитория автотестов.

aqa_codegen генерирует тест в этот чекаут, гоняет его через test_runner,
а затем пушит ветку и открывает MR. Правила проекта агент читает отсюда же
(QA_AGENT_RULES_PATH — файл правил AI-ревью в репо автотестов).

Все пути валидируются: выход за пределы репозитория запрещён.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from ..config import settings

RULES_PATH = os.getenv("QA_AGENT_RULES_PATH", "promtV2/general.txt")


class WorkspaceError(Exception):
    pass


def _resolve(rel_path: str) -> Path:
    repo = settings.tests_repo_dir.resolve()
    target = (repo / rel_path).resolve()
    if not target.is_relative_to(repo):
        raise WorkspaceError(f"Путь выходит за пределы репозитория: {rel_path}")
    return target


def get_project_rules() -> dict:
    """Прочитать правила проекта (правила AI-ревью) из репозитория автотестов.

    Файл задаётся переменной QA_AGENT_RULES_PATH (по умолчанию promtV2/general.txt).
    Вызывай ПЕРЕД генерацией кода — правила обязательны к соблюдению.
    """
    try:
        path = _resolve(RULES_PATH)
    except WorkspaceError as exc:
        return {"status": "error", "error": str(exc)}
    if not path.exists():
        return {
            "status": "error",
            "error": f"Файл правил не найден: {RULES_PATH} в {settings.tests_repo_dir}. "
                     "Проверьте QA_AGENT_RULES_PATH.",
        }
    return {"status": "ok", "rules": path.read_text(encoding="utf-8")}


def read_repo_file(rel_path: str) -> dict:
    """Прочитать файл из репозитория автотестов (page objects, базовые классы, тесты).

    Args:
        rel_path: путь относительно корня репозитория.
    """
    try:
        path = _resolve(rel_path)
    except WorkspaceError as exc:
        return {"status": "error", "error": str(exc)}
    if not path.exists():
        return {"status": "error", "error": f"Файл не найден: {rel_path}"}
    return {"status": "ok", "content": path.read_text(encoding="utf-8")}


def write_repo_file(rel_path: str, content: str) -> dict:
    """Записать файл в локальный чекаут репо автотестов (например, новый тест).

    Args:
        rel_path: путь относительно корня репозитория.
        content: полное содержимое файла.
    """
    try:
        path = _resolve(rel_path)
    except WorkspaceError as exc:
        return {"status": "error", "error": str(exc)}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return {"status": "ok", "path": rel_path}


def list_repo_files(glob_pattern: str = "**/*.kt", limit: int = 200) -> dict:
    """Найти файлы в репо автотестов по glob-шаблону (по умолчанию все Kotlin-файлы).

    Args:
        glob_pattern: например 'src/test/**/pages/*.kt'.
        limit: максимум результатов.
    """
    repo = settings.tests_repo_dir
    if not repo.exists():
        return {"status": "error", "error": f"Репозиторий не найден: {repo}"}
    files = [
        str(p.relative_to(repo))
        for p in sorted(repo.glob(glob_pattern))
        if p.is_file() and ".git" not in p.parts
    ]
    return {"status": "ok", "files": files[:limit], "total": len(files)}


def search_repo_code(query: str, glob_pattern: str = "**/*.kt", limit: int = 50) -> dict:
    """Поиск подстроки по коду репо автотестов. Возвращает файл, номер строки, строку.

    Args:
        query: искомая подстрока (регистронезависимо).
        glob_pattern: какие файлы искать.
        limit: максимум совпадений.
    """
    repo = settings.tests_repo_dir
    if not repo.exists():
        return {"status": "error", "error": f"Репозиторий не найден: {repo}"}
    needle = query.lower()
    matches = []
    for path in sorted(repo.glob(glob_pattern)):
        if not path.is_file() or ".git" in path.parts:
            continue
        try:
            lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            continue
        for i, line in enumerate(lines, 1):
            if needle in line.lower():
                matches.append(
                    {"file": str(path.relative_to(repo)), "line": i, "text": line.strip()}
                )
                if len(matches) >= limit:
                    return {"status": "ok", "matches": matches, "truncated": True}
    return {"status": "ok", "matches": matches, "truncated": False}


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args], cwd=settings.tests_repo_dir, capture_output=True, text=True
    )


def git_create_branch_commit_push(branch: str, commit_message: str) -> dict:
    """Создать ветку из текущей, закоммитить все изменения и запушить.

    Вызывай после зелёного прогона теста. MR затем открывается gitlab-тулами.

    Args:
        branch: имя новой ветки, например 'qa-agent/tms-456-login-test'.
        commit_message: сообщение коммита.
    """
    for step, cmd in [
        ("checkout", ["checkout", "-B", branch]),
        ("add", ["add", "-A"]),
        ("commit", ["commit", "-m", commit_message]),
        ("push", ["push", "-u", "origin", branch]),
    ]:
        proc = _git(*cmd)
        if proc.returncode != 0:
            return {
                "status": "error",
                "step": step,
                "error": (proc.stderr or proc.stdout).strip()[-2000:],
            }
    return {"status": "ok", "branch": branch}


def git_status() -> dict:
    """Показать текущую ветку и незакоммиченные изменения в репо автотестов."""
    branch = _git("rev-parse", "--abbrev-ref", "HEAD")
    status = _git("status", "--short")
    return {
        "status": "ok",
        "branch": branch.stdout.strip(),
        "changes": status.stdout.strip(),
    }
