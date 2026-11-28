"""Crawl run tracking model."""

from tortoise import fields
from tortoise.models import Model
from uuid_extensions import uuid7

from app.config.constants import CrawlRunStatus


class CrawlRun(Model):
    """A single scheduled or manual crawl cycle."""

    class Meta:
        table = "crawl_runs"
        schema = "public"
        ordering = ["-started_at"]

    id = fields.UUIDField(pk=True, default=uuid7)
    started_at = fields.DatetimeField(auto_now_add=True)
    finished_at = fields.DatetimeField(null=True)
    status = fields.CharEnumField(CrawlRunStatus, default=CrawlRunStatus.RUNNING)
    triggered_by = fields.CharField(max_length=32, default="beat")
    stats = fields.JSONField(default=dict)
    error_message = fields.TextField(null=True)
    created_at = fields.DatetimeField(auto_now_add=True)
