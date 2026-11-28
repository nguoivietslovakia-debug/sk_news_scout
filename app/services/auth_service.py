"""Authentication service for registration, login, and current-user lookup."""

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from jose import JWTError, jwt
from loguru import logger
from passlib.context import CryptContext
from tortoise.exceptions import IntegrityError

from app.config.settings import settings
from app.models.user import User
from app.schemas.auth import TokenPairResponse, UserTokenPayload


pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
ACCESS_TOKEN_EXPIRES_MINUTES = 8 * 60
REFRESH_TOKEN_EXPIRES_MINUTES = 30 * 24 * 60


class AuthService:
    """Service for authentication operations."""

    @staticmethod
    def validate_password_strength(password: str) -> tuple[bool, Optional[str]]:
        """Validate password strength requirements."""
        if len(password) < 8:
            return False, "Password must be at least 8 characters long"
        if len(password) > 128:
            return False, "Password must be less than 128 characters long"
        if len(password.encode("utf-8")) > 72:
            return False, "Password must be 72 bytes or fewer for bcrypt"
        if not re.search(r"[A-Z]", password):
            return False, "Password must contain at least one uppercase letter"
        if not re.search(r"[a-z]", password):
            return False, "Password must contain at least one lowercase letter"
        if not re.search(r"\d", password):
            return False, "Password must contain at least one digit"
        if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
            return False, "Password must contain at least one special character"
        return True, None

    @staticmethod
    def hash_password(password: str) -> str:
        """Hash a plaintext password."""
        return pwd_context.hash(password)

    @staticmethod
    def verify_password(password: str, password_hash: str) -> bool:
        """Verify a password against a stored hash."""
        return pwd_context.verify(password, password_hash)

    @staticmethod
    def create_access_token(user: User, expires_minutes: int = ACCESS_TOKEN_EXPIRES_MINUTES) -> str:
        """Create a signed access JWT."""
        return AuthService._create_token(user, "access", expires_minutes)

    @staticmethod
    def create_refresh_token(user: User, expires_minutes: int = REFRESH_TOKEN_EXPIRES_MINUTES) -> str:
        """Create a signed refresh JWT."""
        return AuthService._create_token(user, "refresh", expires_minutes)

    @staticmethod
    def _create_token(user: User, token_type: str, expires_minutes: int) -> str:
        """Create a signed JWT for a user."""
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=expires_minutes)
        role = user.role.value if isinstance(user.role, User.Role) else str(user.role)
        payload = {
            "sub": str(user.id),
            "role": role,
            "token_type": token_type,
            "exp": expires_at,
            "iat": datetime.now(timezone.utc),
        }
        return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")

    @staticmethod
    def decode_token(token: str, expected_token_type: str) -> Optional[dict[str, Any]]:
        """Decode a JWT and verify its token type."""
        try:
            payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
        except JWTError as exc:
            logger.warning(f"JWT verification failed: {exc}")
            return None
        except Exception as exc:
            logger.error(f"Unexpected JWT verification error: {exc}")
            return None

        if payload.get("token_type") != expected_token_type:
            logger.warning(f"Invalid token type: {payload.get('token_type')}")
            return None
        return payload

    @staticmethod
    async def authenticate(email: str, password: str) -> Optional[User]:
        """Return user if credentials are valid."""
        user = await User.get_or_none(email=email.strip().lower(), active=True)
        if user is None:
            return None
        if not AuthService.verify_password(password, user.password_hash):
            return None
        return user

    @staticmethod
    async def create_user(email: str, password: str, role: User.Role) -> Optional[User]:
        """Create a user, returning None when the email already exists."""
        normalized_email = email.strip().lower()
        existing_user = await User.get_or_none(email=normalized_email)
        if existing_user is not None:
            return None
        try:
            return await User.create(
                email=normalized_email,
                password_hash=AuthService.hash_password(password),
                role=role,
                active=True,
            )
        except IntegrityError:
            return None

    @staticmethod
    async def register_user(email: str, password: str, role: User.Role = User.Role.VIEWER) -> Dict[str, Any]:
        """Register a user and return profile plus JWT tokens."""
        normalized_email = email.strip().lower()
        logger.info(f"Starting registration for email: {normalized_email}")

        is_valid, error_message = AuthService.validate_password_strength(password)
        if not is_valid:
            return {"success": False, "error": error_message}

        user = await AuthService.create_user(normalized_email, password, role)
        if user is None:
            return {"success": False, "error": "User with this email already exists"}

        token_pair = AuthService.create_token_pair(user)
        return {
            "success": True,
            "message": "User registered successfully",
            "user": AuthService._serialize_user(user),
            "access_token": token_pair.access_token,
            "refresh_token": token_pair.refresh_token,
            "token_type": token_pair.token_type,
            "expires_in": token_pair.expires_in,
        }

    @staticmethod
    async def login_user(email: str, password: str) -> Dict[str, Any]:
        """Authenticate a user by email and password."""
        user = await AuthService.authenticate(email, password)
        if user is None:
            return {"success": False, "error": "Invalid email or password"}
        if not user.active:
            return {"success": False, "error": "Account is inactive. Please contact support."}

        token_pair = AuthService.create_token_pair(user)
        return {
            "success": True,
            "message": "User logged in successfully",
            "user": AuthService._serialize_user(user),
            "access_token": token_pair.access_token,
            "refresh_token": token_pair.refresh_token,
            "token_type": token_pair.token_type,
            "expires_in": token_pair.expires_in,
        }

    @staticmethod
    async def refresh_token(refresh_token: str) -> Dict[str, Any]:
        """Refresh access and refresh tokens without persistent token storage."""
        user = await AuthService.get_user_from_token(refresh_token, expected_token_type="refresh")
        if user is None:
            return {"success": False, "error": "Invalid or expired refresh token"}

        token_pair = AuthService.create_token_pair(user)
        return {
            "success": True,
            "message": "Token refreshed successfully",
            "user": AuthService._serialize_user(user),
            "access_token": token_pair.access_token,
            "refresh_token": token_pair.refresh_token,
            "token_type": token_pair.token_type,
            "expires_in": token_pair.expires_in,
        }

    @staticmethod
    async def get_current_user(access_token: str) -> Optional[dict]:
        """Resolve the current active user from an access token."""
        user = await AuthService.get_user_from_token(access_token, expected_token_type="access")
        if user is None:
            return None
        return AuthService._serialize_user(user)

    @staticmethod
    async def get_user_from_token(token: str, expected_token_type: str = "access") -> Optional[User]:
        """Return user referenced by a JWT token of the expected type."""
        payload = AuthService.decode_token(token, expected_token_type)
        if payload is None:
            return None
        user_id = payload.get("sub")
        if not user_id:
            return None
        return await User.get_or_none(id=user_id, active=True)

    @staticmethod
    def create_token_pair(user: User) -> TokenPairResponse:
        """Create access and refresh tokens for a user."""
        role = user.role if isinstance(user.role, User.Role) else User.Role(str(user.role))
        return TokenPairResponse(
            access_token=AuthService.create_access_token(user),
            refresh_token=AuthService.create_refresh_token(user),
            expires_in=ACCESS_TOKEN_EXPIRES_MINUTES * 60,
            user=UserTokenPayload(id=user.id, email=user.email, role=role),
        )

    @staticmethod
    def _serialize_user(user: User | Dict[str, Any]) -> Dict[str, Any]:
        """Serialize user records for API responses."""
        if isinstance(user, dict):
            role = user.get("role")
            role_value = role.value if isinstance(role, User.Role) else role
            return {
                "id": str(user["id"]),
                "email": user["email"],
                "role": role_value,
                "active": user.get("active", True),
                "created_at": user.get("created_at"),
                "updated_at": user.get("updated_at"),
            }

        role = user.role.value if isinstance(user.role, User.Role) else str(user.role)
        return {
            "id": str(user.id),
            "email": user.email,
            "role": role,
            "active": user.active,
            "created_at": user.created_at,
            "updated_at": user.updated_at,
        }


auth_service = AuthService()
