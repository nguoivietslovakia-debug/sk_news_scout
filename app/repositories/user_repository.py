"""Repository for user records."""

from app.models.user import User
from app.repositories.base import Pagination


class UserRepository:
    """Database operations for users."""

    @staticmethod
    async def get_one(user_id: str) -> User | None:
        """Return one user by ID."""
        return await User.get_or_none(id=user_id)

    @staticmethod
    async def get_list(
        pagination: Pagination,
        role: User.Role | None = None,
        active: bool | None = None,
    ) -> tuple[list[User], int]:
        """Return paginated users."""
        query = User.all()
        if role is not None:
            query = query.filter(role=role)
        if active is not None:
            query = query.filter(active=active)
        total = await query.count()
        rows = await query.offset(pagination.offset).limit(pagination.limit)
        return rows, total

    @staticmethod
    async def update(user_id: str, data: dict[str, object]) -> User | None:
        """Update a user by ID."""
        user = await User.get_or_none(id=user_id)
        if user is None:
            return None
        for key, value in data.items():
            setattr(user, key, value)
        await user.save()
        return user
