"""Publish event model for idempotent publication tracking."""

from tortoise import fields
from tortoise.models import Model
from uuid_extensions import uuid7


class PublishEvent(Model):
    """A target-specific publication event for a processed article."""

    class Meta:
        table = "publish_events"
        schema = "public"
        unique_together = (("processed_article", "target"),)
        ordering = ["-created_at"]

    id = fields.UUIDField(pk=True, default=uuid7)
    processed_article = fields.ForeignKeyField("models.ArticleProcessed", related_name="publish_events", on_delete=fields.CASCADE)
    target = fields.CharField(max_length=64)
    target_ref = fields.TextField(null=True)
    status = fields.CharField(max_length=64, default="success")
    created_at = fields.DatetimeField(auto_now_add=True)
