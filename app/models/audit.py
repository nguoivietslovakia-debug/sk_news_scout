"""Audit log model."""

from tortoise import fields
from tortoise.models import Model
from uuid_extensions import uuid7


class AuditLog(Model):
    """Immutable audit record for user and AI actions."""

    class Meta:
        table = "audit_logs"
        schema = "public"
        ordering = ["-created_at"]

    id = fields.UUIDField(pk=True, default=uuid7)
    processed_article = fields.ForeignKeyField(
        "models.ArticleProcessed",
        related_name="audit_logs",
        null=True,
        on_delete=fields.SET_NULL,
    )
    actor_user = fields.ForeignKeyField("models.User", related_name="audit_logs", null=True, on_delete=fields.SET_NULL)
    action = fields.CharField(max_length=120)
    metadata = fields.JSONField(default=dict)
    created_at = fields.DatetimeField(auto_now_add=True)
