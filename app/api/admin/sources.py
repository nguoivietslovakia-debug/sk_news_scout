"""Admin source management routes."""

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import JSONResponse

from app.api.deps import get_current_user, require_admin
from app.api.responses import error_response, pagination_meta, success_response
from app.config.constants import SourceType
from app.models.user import User
from app.repositories.audit_repository import AuditLogRepository
from app.repositories.base import Pagination
from app.repositories.source_repository import SourceRepository
from app.schemas.source import SourceCreateRequest, SourceResponse, SourceUpdateRequest

router = APIRouter(prefix="/sources", tags=["admin-sources"], dependencies=[Depends(require_admin)])


@router.get("")
async def list_sources(
    page: int = Query(default=1, ge=1),
    size: int = Query(default=50, ge=1, le=100),
    active: bool | None = None,
    source_type: SourceType | None = None,
    search: str | None = None,
) -> JSONResponse:
    """List sources."""
    rows, total = await SourceRepository.get_list(
        Pagination(page=page, size=size),
        active=active,
        source_type=source_type,
        search_query=search,
    )
    data = [SourceResponse.model_validate(row) for row in rows]
    return success_response(data, "Sources retrieved successfully", pagination_meta(page, size, total))


@router.post("")
async def create_source(payload: SourceCreateRequest, user: User = Depends(get_current_user)) -> JSONResponse:
    """Create a source."""
    source = await SourceRepository.create_one(payload.model_dump())
    await AuditLogRepository.record(
        action="source_created",
        actor_user_id=str(user.id),
        metadata={"resource_type": "source", "resource_id": str(source.id), "name": source.name},
    )
    return success_response(SourceResponse.model_validate(source), "Source created successfully")


@router.patch("/{source_id}")
async def update_source(
    source_id: str,
    payload: SourceUpdateRequest,
    user: User = Depends(get_current_user),
) -> JSONResponse:
    """Update a source."""
    changes = payload.model_dump(exclude_unset=True)
    source = await SourceRepository.update(source_id, changes)
    if source is None:
        return error_response("Source not found", status.HTTP_404_NOT_FOUND)
    await AuditLogRepository.record(
        action="source_updated",
        actor_user_id=str(user.id),
        metadata={
            "resource_type": "source",
            "resource_id": source_id,
            "fields": sorted(changes.keys()),
        },
    )
    return success_response(SourceResponse.model_validate(source), "Source updated successfully")
