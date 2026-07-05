from app.tools import workspace as ws


def _patch_repo(monkeypatch, tmp_path):
    class FakeSettings:
        tests_repo_dir = tmp_path
    monkeypatch.setattr(ws, "settings", FakeSettings)


def test_read_write_roundtrip(monkeypatch, tmp_path):
    _patch_repo(monkeypatch, tmp_path)
    assert ws.write_repo_file("src/test/LoginTest.kt", "class LoginTest")["status"] == "ok"
    result = ws.read_repo_file("src/test/LoginTest.kt")
    assert result["content"] == "class LoginTest"


def test_path_escape_forbidden(monkeypatch, tmp_path):
    _patch_repo(monkeypatch, tmp_path)
    assert ws.read_repo_file("../../etc/passwd")["status"] == "error"
    assert ws.write_repo_file("../evil.txt", "x")["status"] == "error"


def test_search_repo_code(monkeypatch, tmp_path):
    _patch_repo(monkeypatch, tmp_path)
    ws.write_repo_file("pages/LoginPage.kt", 'val emailField = byId("email_input")')
    ws.write_repo_file("pages/HomePage.kt", 'val title = byId("home_title")')
    result = ws.search_repo_code("email_input")
    assert result["status"] == "ok"
    assert len(result["matches"]) == 1
    assert result["matches"][0]["file"] == "pages/LoginPage.kt"


def test_project_rules(monkeypatch, tmp_path):
    _patch_repo(monkeypatch, tmp_path)
    monkeypatch.setattr(ws, "RULES_PATH", "rules/ai-review.md")
    missing = ws.get_project_rules()
    assert missing["status"] == "error"

    ws.write_repo_file("rules/ai-review.md", "# Правила\n1. Никаких Thread.sleep")
    found = ws.get_project_rules()
    assert found["status"] == "ok"
    assert "Thread.sleep" in found["rules"]
