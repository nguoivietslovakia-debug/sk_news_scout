"""Audit log admin API schemas."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class AuditLogResponse(BaseModel):
    """Audit log response schema."""

    id: UUID
    processed_article_id: UUID | None
    actor_user_id: UUID | None
    actor_email: str | None
    action: str
    metadata: dict[str, Any]
    created_at: datetime
