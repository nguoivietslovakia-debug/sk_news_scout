"""Celery application configuration."""

from celery import Celery
from celery.schedules import crontab

from app.config.settings import settings

def _beat_schedule(crawl_times: str) -> dict:
    """Build the beat schedule from CRAWL_TIMES (comma-separated HH:MM, Europe/Bratislava).

    Audit 2026-12: the fixed 21:00 run always found 0 due sources because every
    source is "daily"; the default is now one run at 09:00.
    """
    schedule: dict = {}
    for item in [part.strip() for part in crawl_times.split(",") if part.strip()]:
        hour, _, minute = item.partition(":")
        schedule[f"crawl-cycle-{hour.zfill(2)}{(minute or '0').zfill(2)}"] = {
            "task": "app.workers.tasks.crawl_cycle",
            "schedule": crontab(hour=int(hour), minute=int(minute or 0)),
            "args": ("beat",),
        }
    return schedule


celery_app = Celery(
    "sk_scout",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    timezone="Europe/Bratislava",
    task_track_started=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    result_expires=86400,
    beat_schedule=_beat_schedule(settings.crawl_times),
)

