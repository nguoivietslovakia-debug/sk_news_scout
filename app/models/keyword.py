"""Keyword rules used by classification and scoring."""

from tortoise import fields
from tortoise.models import Model
from uuid_extensions import uuid7

from app.config.constants import Language


class Keyword(Model):
    """Editable keyword used for filters, categories, and priority boosts."""

    class Meta:
        table = "keywords"
        schema = "public"
        ordering = ["category", "term"]

    id = fields.UUIDField(pk=True, default=uuid7)
    category = fields.CharField(max_length=64)
    language = fields.CharEnumField(Language)
    term = fields.CharField(max_length=255)
    weight = fields.IntField(default=1)
    keyword_type = fields.CharField(max_length=64, default="category")
    active = fields.BooleanField(default=True)
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)
