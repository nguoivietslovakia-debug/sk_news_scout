"""Admin user management routes."""

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import JSONResponse

from app.api.deps import get_current_user, require_admin
from app.api.responses import error_response, pagination_meta, success_response
from app.models.user import User
from app.repositories.audit_repository import AuditLogRepository
from app.repositories.base import Pagination
from app.repositories.user_repository import UserRepository
from app.schemas.user import UserResponse, UserUpdateRequest

router = APIRouter(prefix="/users", tags=["admin-users"], dependencies=[Depends(require_admin)])


@router.get("")
async def list_users(
    page: int = Query(default=1, ge=1),
    size: int = Query(default=50, ge=1, le=100),
    role: User.Role | None = None,
    active: bool | None = None,
) -> JSONResponse:
    """List users."""
    rows, total = await UserRepository.get_list(Pagination(page=page, size=size), role=role, active=active)
    data = [UserResponse.model_validate(row) for row in rows]
    return success_response(data, "Users retrieved successfully", pagination_meta(page, size, total))


@router.patch("/{user_id}")
async def update_user(
    user_id: str,
    payload: UserUpdateRequest,
    current_user: User = Depends(get_current_user),
) -> JSONResponse:
    """Update a user role or active flag."""
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        user = await UserRepository.get_one(user_id)
        if user is None:
            return error_response("User not found", status.HTTP_404_NOT_FOUND)
        return success_response(UserResponse.model_validate(user), "User retrieved successfully")
    if user_id == str(current_user.id) and (
        changes.get("active") is False or changes.get("role") not in (None, User.Role.ADMIN)
    ):
        return error_response("You cannot disable or demote your own admin account", status.HTTP_400_BAD_REQUEST)

    user = await UserRepository.update(user_id, changes)
    if user is None:
        return error_response("User not found", status.HTTP_404_NOT_FOUND)
    await AuditLogRepository.record(
        action="user_updated",
        actor_user_id=str(current_user.id),
        metadata={"resource_type": "user", "resource_id": user_id, "fields": sorted(changes.keys())},
    )
    return success_response(UserResponse.model_validate(user), "User updated successfully")


@router.delete("/{user_id}")
async def deactivate_user(user_id: str, current_user: User = Depends(get_current_user)) -> JSONResponse:
    """Soft-delete a user by deactivating the account."""
    if user_id == str(current_user.id):
        return error_response("You cannot deactivate your own admin account", status.HTTP_400_BAD_REQUEST)
    user = await UserRepository.update(user_id, {"active": False})
    if user is None:
        return error_response("User not found", status.HTTP_404_NOT_FOUND)
    await AuditLogRepository.record(
        action="user_deactivated",
        actor_user_id=str(current_user.id),
        metadata={"resource_type": "user", "resource_id": user_id},
    )
    return success_response(UserResponse.model_validate(user), "User deactivated successfully")
