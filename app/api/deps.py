"""FastAPI dependencies for auth and pagination."""

from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.models.user import User
from app.services.auth_service import auth_service

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme)) -> User:
    """Return current user from a Bearer access token."""
    if credentials and credentials.scheme.lower() == "bearer":
        user = await auth_service.get_user_from_token(credentials.credentials, expected_token_type="access")
        if user is not None:
            return user

    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")


async def require_editor(user: User = Depends(get_current_user)) -> User:
    """Require editor or admin role."""
    if user.role not in {User.Role.ADMIN, User.Role.EDITOR}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Editor access required")
    return user


async def require_admin(user: User = Depends(get_current_user)) -> User:
    """Require admin role."""
    if user.role != User.Role.ADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return user
