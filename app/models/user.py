"""Admin user model."""

from enum import Enum

from tortoise import fields
from tortoise.models import Model
from uuid_extensions import uuid7


class User(Model):
    """Admin, editor, or viewer account."""

    class Meta:
        table = "users"
        schema = "public"
        ordering = ["email"]

    class Role(str, Enum):
        ADMIN = "admin"
        EDITOR = "editor"
        VIEWER = "viewer"

    id = fields.UUIDField(pk=True, default=uuid7)
    email = fields.CharField(max_length=255, unique=True)
    password_hash = fields.TextField()
    role = fields.CharEnumField(Role, default=Role.VIEWER)
    active = fields.BooleanField(default=True)
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)
