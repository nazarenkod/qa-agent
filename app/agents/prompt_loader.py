from pathlib import Path

_PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"
_PERSONA = (_PROMPTS_DIR / "persona.md").read_text(encoding="utf-8")


def load_prompt(name: str, with_persona: bool = True) -> str:
    """Читает промпт агента из app/prompts/<name>.md, добавляя общую персону."""
    body = (_PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8")
    return f"{_PERSONA}\n\n---\n\n{body}" if with_persona else body
