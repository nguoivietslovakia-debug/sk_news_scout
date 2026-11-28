"""Admin category management routes."""

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import JSONResponse

from app.api.deps import get_current_user, require_admin
from app.api.responses import error_response, pagination_meta, success_response
from app.models.user import User
from app.repositories.audit_repository import AuditLogRepository
from app.repositories.base import Pagination
from app.repositories.category_repository import CategoryRepository
from app.schemas.category import CategoryCreateRequest, CategoryResponse, CategoryUpdateRequest

router = APIRouter(prefix="/categories", tags=["admin-categories"], dependencies=[Depends(require_admin)])


@router.get("")
async def list_categories(
    page: int = Query(default=1, ge=1),
    size: int = Query(default=50, ge=1, le=100),
    active: bool | None = None,
) -> JSONResponse:
    """List categories."""
    rows, total = await CategoryRepository.get_list(Pagination(page=page, size=size), active=active)
    data = [CategoryResponse.model_validate(row) for row in rows]
    return success_response(data, "Categories retrieved successfully", pagination_meta(page, size, total))


@router.post("")
async def create_category(
    payload: CategoryCreateRequest,
    user: User = Depends(get_current_user),
) -> JSONResponse:
    """Create a category."""
    category = await CategoryRepository.create_one(payload.model_dump())
    await AuditLogRepository.record(
        action="category_created",
        actor_user_id=str(user.id),
        metadata={"resource_type": "category", "resource_id": str(category.id), "slug": category.slug},
    )
    return success_response(CategoryResponse.model_validate(category), "Category created successfully")


@router.patch("/{category_id}")
async def update_category(
    category_id: str,
    payload: CategoryUpdateRequest,
    user: User = Depends(get_current_user),
) -> JSONResponse:
    """Update a category."""
    changes = payload.model_dump(exclude_unset=True)
    category = await CategoryRepository.update(category_id, changes)
    if category is None:
        return error_response("Category not found", status.HTTP_404_NOT_FOUND)
    await AuditLogRepository.record(
        action="category_updated",
        actor_user_id=str(user.id),
        metadata={"resource_type": "category", "resource_id": category_id, "fields": sorted(changes.keys())},
    )
    return success_response(CategoryResponse.model_validate(category), "Category updated successfully")
