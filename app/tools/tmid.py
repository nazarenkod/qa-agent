"""Индекс связей «кейс ТМС ↔ автотест» по тегу tmid в Kotlin-коде.

Поддерживаемые формы записи (все регистронезависимо по слову tmid):
    @Tmid("TMS-123")
    @TmId("TMS-123")
    tmid = "TMS-123"
    @Tag("tmid:TMS-123")
    // tmid: TMS-123

Ядро для coverage_analyst (дыры покрытия) и consistency_checker (найти тест по кейсу).
"""
from __future__ import annotations

import re
from pathlib import Path

from ..config import settings

_TMID_RE = re.compile(
    r"""tmid["'\s:=\(\)]*[\"']?(?P<id>[A-Za-z][A-Za-z0-9_]*-\d+)""",
    re.IGNORECASE,
)
_CLASS_RE = re.compile(r"^\s*(?:open\s+|abstract\s+)?class\s+(\w+)", re.MULTILINE)
_FUN_RE = re.compile(r"fun\s+(?:`([^`]+)`|(\w+))\s*\(")


def extract_tmids(source: str) -> list[dict]:
    """Достаёт из Kotlin-исходника все tmid с ближайшим тестовым методом/классом."""
    results = []
    class_match = _CLASS_RE.search(source)
    class_name = class_match.group(1) if class_match else ""

    for match in _TMID_RE.finditer(source):
        tail = source[match.end():]
        fun_match = _FUN_RE.search(tail[:2000])
        method = ""
        if fun_match:
            method = fun_match.group(1) or fun_match.group(2)
        results.append({"tmid": match.group("id").upper(), "class": class_name,
                        "method": method})
    return results


def build_tmid_index() -> dict:
    """Просканировать весь репозиторий автотестов и построить индекс tmid → тесты.

    Returns:
        dict: {tmid: [{file, class, method}]}, плюс список дублей.
    """
    repo = settings.tests_repo_dir
    if not repo.exists():
        return {"status": "error", "error": f"Репозиторий не найден: {repo}"}

    index: dict[str, list[dict]] = {}
    for path in sorted(repo.glob("**/*.kt")):
        if ".git" in path.parts:
            continue
        try:
            source = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for entry in extract_tmids(source):
            index.setdefault(entry["tmid"], []).append(
                {"file": str(path.relative_to(repo)),
                 "class": entry["class"], "method": entry["method"]}
            )

    duplicates = {tmid: hits for tmid, hits in index.items() if len(hits) > 1}
    return {"status": "ok", "index": index, "duplicate_tmids": list(duplicates),
            "total_tmids": len(index)}


def find_test_by_tmid(tmid: str) -> dict:
    """Найти автотест(ы) по ID кейса ТМС (например 'TMS-456')."""
    result = build_tmid_index()
    if result.get("status") != "ok":
        return result
    hits = result["index"].get(tmid.upper(), [])
    if not hits:
        return {"status": "ok", "found": False, "tests": [],
                "hint": f"Автотест с tmid {tmid} не найден — можно сгенерировать (aqa_codegen)."}
    return {"status": "ok", "found": True, "tests": hits}
