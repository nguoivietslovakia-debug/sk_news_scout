"""Repository for audit log records."""

from typing import Any

from app.models.audit import AuditLog
from app.repositories.base import Pagination


class AuditLogRepository:
    """Database operations for audit logs."""

    @staticmethod
    async def record(
        action: str,
        actor_user_id: str | None = None,
        processed_article_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> AuditLog:
        """Create an audit record."""
        payload: dict[str, Any] = {"action": action, "metadata": metadata or {}}
        if actor_user_id:
            payload["actor_user_id"] = actor_user_id
        if processed_article_id:
            payload["processed_article_id"] = processed_article_id
        return await AuditLog.create(**payload)

    @staticmethod
    async def get_list(
        pagination: Pagination,
        action: str | None = None,
        actor_email: str | None = None,
        processed_article_id: str | None = None,
    ) -> tuple[list[AuditLog], int]:
        """Return paginated audit logs with optional filters."""
        query = AuditLog.all().select_related("actor_user", "processed_article")
        if action:
            query = query.filter(action=action)
        if actor_email:
            query = query.filter(actor_user__email__icontains=actor_email)
        if processed_article_id:
            query = query.filter(processed_article_id=processed_article_id)
        total = await query.count()
        rows = await query.offset(pagination.offset).limit(pagination.limit)
        return rows, total
