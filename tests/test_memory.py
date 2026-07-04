from app.memory import LessonStore


def test_record_and_recall_by_tags(tmp_path):
    store = LessonStore(tmp_path / "m.sqlite3")
    store.record("aqa_codegen", "На iOS локатор по тексту нестабилен, использовать semantics id",
                 tags=["ios", "locator"])
    store.record("aqa_codegen", "Ждать анимацию шторки через explicit wait",
                 tags=["android", "flaky"])
    store.record("test_designer", "Не забывать кейсы на отзыв permissions",
                 tags=["permissions"])

    lessons = store.recall(agent="aqa_codegen", tags=["ios", "login"])
    assert len(lessons) == 1
    assert "semantics id" in lessons[0].lesson


def test_recall_without_tags_returns_all_for_agent(tmp_path):
    store = LessonStore(tmp_path / "m.sqlite3")
    store.record("aqa_codegen", "урок 1", tags=["a"])
    store.record("aqa_codegen", "урок 2", tags=["b"])
    assert len(store.recall(agent="aqa_codegen")) == 2


def test_ranking_prefers_more_tag_overlap(tmp_path):
    store = LessonStore(tmp_path / "m.sqlite3")
    store.record("a", "менее релевантный", tags=["ios"])
    store.record("a", "более релевантный", tags=["ios", "login"])
    lessons = store.recall(agent="a", tags=["ios", "login"], limit=2)
    assert lessons[0].lesson == "более релевантный"


def test_human_source(tmp_path):
    store = LessonStore(tmp_path / "m.sqlite3")
    store.record("orchestrator", "фидбек", tags=["routing"], source="human")
    assert store.recall(agent="orchestrator")[0].source == "human"
