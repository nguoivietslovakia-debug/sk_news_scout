"""Category taxonomy model."""

from tortoise import fields
from tortoise.models import Model
from uuid_extensions import uuid7


class Category(Model):
    """Editable article category and navigation grouping."""

    class Meta:
        table = "categories"
        schema = "public"
        ordering = ["navigation_group", "label_vi"]

    id = fields.UUIDField(pk=True, default=uuid7)
    slug = fields.CharField(max_length=64, unique=True)
    label_vi = fields.CharField(max_length=120)
    navigation_group = fields.CharField(max_length=120, default="")
    active = fields.BooleanField(default=True)
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)
