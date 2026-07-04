"""Локальный запуск автотестов на Mac Studio: Maven + TestNG + Appium.

Этап 0: полностью реализованы генерация testng.xml и разбор testng-results.xml
(это ядро цикла generate→run→analyze→fix). Сам запуск — subprocess `mvn test`,
включается на Mac Studio (этап 3).
"""
from __future__ import annotations

import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from ..config import settings

_TESTNG_TEMPLATE = """<?xml version=\"1.0\" encoding=\"UTF-8\"?>
<!DOCTYPE suite SYSTEM \"https://testng.org/testng-1.0.dtd\">
<suite name=\"qa-agent-run\" verbose=\"1\">
  <test name=\"qa-agent-test\">
    <classes>
{classes}
    </classes>
  </test>
</suite>
"""


def build_testng_xml(test_classes: list[str], methods: dict[str, list[str]] | None = None) -> str:
    """Собирает временный testng.xml под конкретные классы/методы.

    Args:
        test_classes: FQCN тестовых классов.
        methods: опционально {класс: [методы]} — ограничить запуск методами.
    """
    blocks = []
    methods = methods or {}
    for cls in test_classes:
        selected = methods.get(cls)
        if selected:
            includes = "\n".join(
                f'          <include name="{m}"/>' for m in selected
            )
            blocks.append(
                f'      <class name="{cls}">\n        <methods>\n{includes}\n'
                f"        </methods>\n      </class>"
            )
        else:
            blocks.append(f'      <class name="{cls}"/>')
    return _TESTNG_TEMPLATE.format(classes="\n".join(blocks))


def parse_testng_results(xml_text: str) -> dict:
    """Разбирает testng-results.xml в структуру для LLM-анализа.

    Returns:
        dict: counters + список тестов со статусом, а для упавших — exception,
        message и стектрейс (обрезан до полезного размера).
    """
    root = ET.fromstring(xml_text)
    summary = {
        "total": int(root.get("total", 0)),
        "passed": int(root.get("passed", 0)),
        "failed": int(root.get("failed", 0)),
        "skipped": int(root.get("skipped", 0)),
    }
    tests = []
    for tm in root.iter("test-method"):
        if tm.get("is-config") == "true":
            continue
        entry = {
            "class": tm.get("class") or (tm.get("signature", "").split(".")[0]),
            "name": tm.get("name", ""),
            "status": tm.get("status", ""),
            "duration_ms": int(tm.get("duration-ms", 0)),
        }
        exception = tm.find("exception")
        if exception is not None:
            message = exception.findtext("message", default="") or ""
            stack = exception.findtext("full-stacktrace", default="") or ""
            entry["exception"] = {
                "class": exception.get("class", ""),
                "message": message.strip(),
                "stacktrace": "\n".join(stack.strip().splitlines()[:25]),
            }
        tests.append(entry)
    return {"summary": summary, "tests": tests}


def run_tests(test_classes: list[str], methods: dict[str, list[str]] | None = None,
              timeout_minutes: int = 30) -> dict:
    """Запустить тесты через Maven+TestNG в локальном чекауте репо автотестов.

    Args:
        test_classes: FQCN тестовых классов для запуска.
        methods: опционально {класс: [методы]}.
        timeout_minutes: таймаут на прогон.

    Returns:
        dict: результат разбора testng-results.xml + хвост лога Maven при сбое.
    """
    repo = settings.tests_repo_dir
    if not repo.exists():
        return {
            "status": "error",
            "error": f"Репозиторий автотестов не найден: {repo}. "
                     f"Настройте QA_AGENT_TESTS_REPO_DIR (этап 3, Mac Studio).",
        }

    suite_xml = build_testng_xml(test_classes, methods)
    with tempfile.NamedTemporaryFile(
        "w", suffix=".xml", prefix="qa-agent-testng-", delete=False
    ) as f:
        f.write(suite_xml)
        suite_path = f.name

    cmd = [
        settings.maven_bin, "test",
        f"-Dsurefire.suiteXmlFiles={suite_path}",
        f"-Dappium.url={settings.appium_url}",
    ]
    proc = subprocess.run(
        cmd, cwd=repo, capture_output=True, text=True, timeout=timeout_minutes * 60
    )

    results_path = repo / "target" / "surefire-reports" / "testng-results.xml"
    if results_path.exists():
        parsed = parse_testng_results(results_path.read_text())
    else:
        parsed = {"summary": None, "tests": []}

    out = {"status": "ok" if proc.returncode == 0 else "failed", **parsed}
    if proc.returncode != 0:
        out["maven_log_tail"] = "\n".join(proc.stdout.splitlines()[-60:])
    return out
