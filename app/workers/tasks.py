"""Celery task definitions."""

import asyncio

from celery import shared_task
from tortoise import Tortoise

from app.db.tortoise import TORTOISE_ORM
from app.services.crawler_pipeline_service import crawler_pipeline_service
from app.services.source_metadata_backfill_service import source_metadata_backfill_service
from app.workers.celery_app import celery_app


async def _run_with_tortoise(coro):
    """Initialize Tortoise for Celery task execution."""
    await Tortoise.init(config=TORTOISE_ORM)
    try:
        return await coro
    finally:
        await Tortoise.close_connections()


@celery_app.task(name="app.workers.tasks.crawl_cycle")
def crawl_cycle(triggered_by: str = "beat") -> dict:
    """Run the crawler cycle in a worker process."""
    return asyncio.run(_run_with_tortoise(crawler_pipeline_service.run_crawl_cycle(triggered_by=triggered_by)))


@celery_app.task(name="app.workers.tasks.backfill_source_metadata")
def backfill_source_metadata() -> dict:
    """Backfill one bounded batch of existing raw articles."""
    return asyncio.run(_run_with_tortoise(source_metadata_backfill_service.run_batch()))
