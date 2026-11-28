"""Admin audit log routes."""

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse

from app.api.deps import require_admin
from app.api.responses import pagination_meta, success_response
from app.repositories.audit_repository import AuditLogRepository
from app.repositories.base import Pagination
from app.schemas.audit import AuditLogResponse

router = APIRouter(prefix="/audit", tags=["admin-audit"], dependencies=[Depends(require_admin)])


@router.get("")
async def list_audit_logs(
    page: int = Query(default=1, ge=1),
    size: int = Query(default=50, ge=1, le=100),
    action: str | None = None,
    actor_email: str | None = None,
    processed_article_id: str | None = None,
) -> JSONResponse:
    """List audit logs."""
    rows, total = await AuditLogRepository.get_list(
        Pagination(page=page, size=size),
        action=action,
        actor_email=actor_email,
        processed_article_id=processed_article_id,
    )
    data = [
        AuditLogResponse(
            id=row.id,
            processed_article_id=row.processed_article_id,
            actor_user_id=row.actor_user_id,
            actor_email=row.actor_user.email if row.actor_user else None,
            action=row.action,
            metadata=row.metadata or {},
            created_at=row.created_at,
        )
        for row in rows
    ]
    return success_response(data, "Audit logs retrieved successfully", pagination_meta(page, size, total))
