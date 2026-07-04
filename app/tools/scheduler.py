"""Планировщик задач (требование: «задавать задачи по расписанию из чата»).

APScheduler с персистентным SQLite-jobstore: джобы переживают рестарт сервиса.
Каждая сработка кладёт задачу в общую очередь — выполняется тем же воркером,
что и команды из чата.
"""
from __future__ import annotations

from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from ..config import settings
from ..task_queue import TaskQueue

_scheduler: BackgroundScheduler | None = None


def _enqueue_scheduled(instruction: str, reply_thread: str | None = None) -> None:
    TaskQueue(settings.queue_db).enqueue(
        kind="scheduled",
        payload={"text": instruction},
        source="scheduler",
        thread_key=reply_thread,
    )


def get_scheduler() -> BackgroundScheduler:
    global _scheduler
    if _scheduler is None:
        _scheduler = BackgroundScheduler(
            jobstores={"default": SQLAlchemyJobStore(url=f"sqlite:///{settings.scheduler_db}")},
            timezone=settings.timezone,
        )
    return _scheduler


def start_scheduler() -> None:
    scheduler = get_scheduler()
    if not scheduler.running:
        scheduler.start()


# --- function tools для агента ---

def schedule_task(cron: str, instruction: str, reply_thread: str = "") -> dict:
    """Создать регулярную задачу по cron-расписанию.

    Args:
        cron: 5-польное cron-выражение, например '0 10 * * 2' (вторник 10:00).
        instruction: команда агенту, например 'сверь ТМС с кодом и пришли отчёт'.
        reply_thread: тред Google Chat для отчёта (обычно текущий тред диалога).

    Returns:
        dict с id созданной джобы и следующим временем запуска.
    """
    scheduler = get_scheduler()
    job = scheduler.add_job(
        _enqueue_scheduled,
        CronTrigger.from_crontab(cron, timezone=settings.timezone),
        kwargs={"instruction": instruction, "reply_thread": reply_thread or None},
        name=instruction[:80],
    )
    return {"status": "ok", "job_id": job.id, "next_run": str(job.next_run_time)}


def list_schedules() -> dict:
    """Показать все регулярные задачи агента."""
    jobs = get_scheduler().get_jobs()
    return {
        "jobs": [
            {"job_id": j.id, "name": j.name, "next_run": str(j.next_run_time)}
            for j in jobs
        ]
    }


def delete_schedule(job_id: str) -> dict:
    """Удалить регулярную задачу по её job_id (см. list_schedules)."""
    get_scheduler().remove_job(job_id)
    return {"status": "ok", "deleted": job_id}
