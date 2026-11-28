"""LLM usage and budget ledger models."""

from tortoise import fields
from tortoise.models import Model
from uuid_extensions import uuid7


class LLMUsageLog(Model):
    """Per-call model usage and prompt audit metadata."""

    class Meta:
        table = "llm_usage_logs"
        schema = "public"
        ordering = ["-created_at"]
        unique_together = (("correlation_id", "model"),)

    id = fields.UUIDField(pk=True, default=uuid7)
    processed_article = fields.ForeignKeyField(
        "models.ArticleProcessed",
        related_name="llm_usage_logs",
        null=True,
        on_delete=fields.SET_NULL,
    )
    correlation_id = fields.UUIDField()
    model = fields.CharField(max_length=120)
    prompt_hash = fields.CharField(max_length=64)
    prompt_tokens = fields.IntField(default=0)
    completion_tokens = fields.IntField(default=0)
    cost_usd = fields.DecimalField(max_digits=14, decimal_places=8, default=0)
    operations = fields.JSONField(default=list)
    status = fields.CharField(max_length=32, default="started")
    pricing_status = fields.CharField(max_length=32, default="unavailable")
    usage_details = fields.JSONField(default=list)
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)


class BudgetLedger(Model):
    """Daily model spend totals."""

    class Meta:
        table = "budget_ledger"
        schema = "public"
        ordering = ["-day"]

    id = fields.UUIDField(pk=True, default=uuid7)
    day = fields.DateField(unique=True)
    openai_usd = fields.DecimalField(max_digits=14, decimal_places=8, default=0)
    gemini_usd = fields.DecimalField(max_digits=14, decimal_places=8, default=0)
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)
