from app.task_queue import TaskQueue


def test_enqueue_claim_complete(tmp_path):
    queue = TaskQueue(tmp_path / "q.sqlite3")
    task_id = queue.enqueue(
        "chat_message", {"text": "привет"}, source="chat", thread_key="spaces/A/threads/B"
    )

    task = queue.claim_next()
    assert task is not None
    assert task.id == task_id
    assert task.payload["text"] == "привет"
    assert task.thread_key == "spaces/A/threads/B"
    assert task.status == "running"

    # вторая claim не должна отдать ту же задачу
    assert queue.claim_next() is None

    queue.complete(task.id, "готово")
    assert queue.get(task.id).status == "done"
    assert queue.pending_count() == 0


def test_fifo_order(tmp_path):
    queue = TaskQueue(tmp_path / "q.sqlite3")
    first = queue.enqueue("chat_message", {"text": "1"}, source="chat")
    queue.enqueue("chat_message", {"text": "2"}, source="chat")
    assert queue.claim_next().id == first


def test_fail(tmp_path):
    queue = TaskQueue(tmp_path / "q.sqlite3")
    task_id = queue.enqueue("scheduled", {"text": "x"}, source="scheduler")
    task = queue.claim_next()
    queue.fail(task.id, "boom")
    assert queue.get(task_id).status == "failed"
