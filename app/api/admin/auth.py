"""Admin authentication routes."""

from typing import Optional

from fastapi import APIRouter, Depends, Header, status
from fastapi.responses import JSONResponse
from loguru import logger

from app.api.deps import get_current_user
from app.api.responses import error_response, success_response
from app.models.user import User
from app.repositories.audit_repository import AuditLogRepository
from app.schemas.auth import LoginRequest, RefreshTokenRequest, RegisterRequest, TokenPairResponse, UserTokenPayload
from app.schemas.user import UserResponse
from app.services.auth_service import auth_service

router = APIRouter(prefix="/auth", tags=["admin-auth"])


@router.post("/register")
async def register(
    payload: RegisterRequest,
    authorization: Optional[str] = Header(default=None),
    x_user_role: Optional[str] = Header(default=None),
) -> JSONResponse:
    """Register a user and return access/refresh tokens."""
    try:
        # SECURITY: public self-registration is disabled. Every new account
        # (admin, editor or viewer) must be created by a logged-in admin.
        # The first admin is created with the seed/CLI script on the server.
        if not await _is_admin_registration_authorized(authorization, x_user_role):
            return error_response(
                "Registration requires an admin access token",
                status.HTTP_403_FORBIDDEN,
            )

        result = await auth_service.register_user(payload.email, payload.password, payload.role)
        if not result["success"]:
            status_code = status.HTTP_409_CONFLICT if "exists" in result["error"] else status.HTTP_400_BAD_REQUEST
            return error_response(result["error"], status_code)
        actor = await _get_actor_from_authorization(authorization)
        await AuditLogRepository.record(
            action="user_created",
            actor_user_id=str(actor.id) if actor else None,
            metadata={
                "resource_type": "user",
                "resource_email": result["user"]["email"],
                "role": result["user"]["role"],
            },
        )
        return success_response(_token_response_from_result(result), "User registered successfully")
    except Exception as exc:
        logger.error(f"Registration error: {exc}")
        return error_response("Internal server error", status.HTTP_500_INTERNAL_SERVER_ERROR)


@router.post("/login")
async def login(payload: LoginRequest) -> JSONResponse:
    """Login and return access/refresh tokens."""
    try:
        result = await auth_service.login_user(email=payload.email, password=payload.password)
        if not result["success"]:
            return error_response(result["error"], status.HTTP_401_UNAUTHORIZED)
        return success_response(_token_response_from_result(result), "User logged in successfully")
    except Exception as exc:
        logger.error(f"Login error: {exc}")
        return error_response("Internal server error", status.HTTP_500_INTERNAL_SERVER_ERROR)


@router.post("/refresh")
async def refresh_token(payload: RefreshTokenRequest) -> JSONResponse:
    """Refresh access and refresh tokens."""
    try:
        result = await auth_service.refresh_token(payload.refresh_token)
        if not result["success"]:
            return error_response(result["error"], status.HTTP_401_UNAUTHORIZED)
        return success_response(_token_response_from_result(result), "Token refreshed successfully")
    except Exception as exc:
        logger.error(f"Token refresh error: {exc}")
        return error_response("Internal server error", status.HTTP_500_INTERNAL_SERVER_ERROR)


@router.post("/logout")
async def logout() -> JSONResponse:
    """Acknowledge stateless JWT logout."""
    return success_response({"status": "success"}, "Stateless JWT logout acknowledged")


@router.get("/me")
async def me(user: User = Depends(get_current_user)) -> JSONResponse:
    """Return the current authenticated user."""
    return success_response(UserResponse.model_validate(user), "Current user retrieved successfully")


async def _is_admin_registration_authorized(authorization: Optional[str], x_user_role: Optional[str]) -> bool:
    """Return whether admin registration is authorized.

    SECURITY: the former ``x-user-role: admin`` header bypass was removed – any
    anonymous client could send it and create an admin account. Only a valid
    admin access token may create admin users. ``x_user_role`` is ignored.
    """
    if not authorization:
        return False
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        return False

    user = await auth_service.get_user_from_token(token, expected_token_type="access")
    return user is not None and user.role == User.Role.ADMIN


async def _get_actor_from_authorization(authorization: Optional[str]) -> Optional[User]:
    """Resolve a user from an Authorization header when present."""
    if not authorization:
        return None
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        return None
    return await auth_service.get_user_from_token(token, expected_token_type="access")


def _token_response_from_result(result: dict) -> TokenPairResponse:
    """Convert service result dictionaries into the public token response schema."""
    return TokenPairResponse(
        access_token=result["access_token"],
        refresh_token=result["refresh_token"],
        token_type=result["token_type"],
        expires_in=result["expires_in"],
        user=UserTokenPayload(
            id=result["user"]["id"],
            email=result["user"]["email"],
            role=result["user"]["role"],
        ),
    )
