"""Celery application configuration."""

from celery import Celery
from celery.schedules import crontab

from app.config.settings import settings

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
    beat_schedule={
        "crawl-cycle-0900": {
            "task": "app.workers.tasks.crawl_cycle",
            "schedule": crontab(hour=9, minute=0),
            "args": ("beat",),
        },
        "crawl-cycle-2100": {
            "task": "app.workers.tasks.crawl_cycle",
            "schedule": crontab(hour=21, minute=0),
            "args": ("beat",),
        },
        # "source-metadata-backfill": {
        #     "task": "app.workers.tasks.backfill_source_metadata",
        #     "schedule": crontab(minute="*/10"),
        # },
    },
)
