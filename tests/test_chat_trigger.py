from app.triggers.chat_pubsub import _extract_task


def test_extract_message_event():
    event = {
        "type": "MESSAGE",
        "space": {"name": "spaces/AAA"},
        "message": {
            "text": "@qa-agent сгенерируй тесты по PROJ-123",
            "argumentText": " сгенерируй тесты по PROJ-123",
            "thread": {"name": "spaces/AAA/threads/BBB"},
            "sender": {"displayName": "Дмитрий"},
        },
    }
    task = _extract_task(event)
    assert task == {
        "text": "сгенерируй тесты по PROJ-123",
        "space": "spaces/AAA",
        "thread": "spaces/AAA/threads/BBB",
        "sender": "Дмитрий",
    }


def test_non_message_events_ignored():
    assert _extract_task({"type": "ADDED_TO_SPACE"}) is None
    assert _extract_task({"type": "MESSAGE", "message": {"text": "  "}}) is None
