"""Repository for categories."""

from typing import Any

from app.models.category import Category
from app.repositories.base import Pagination


class CategoryRepository:
    """Database operations for categories."""

    @staticmethod
    async def get_active() -> list[Category]:
        """Return active categories."""
        return await Category.filter(active=True)

    @staticmethod
    async def get_one(category_id: str) -> Category | None:
        """Return one category by ID."""
        return await Category.get_or_none(id=category_id)

    @staticmethod
    async def get_list(pagination: Pagination, active: bool | None = None) -> tuple[list[Category], int]:
        """Return paginated categories."""
        query = Category.all()
        if active is not None:
            query = query.filter(active=active)
        total = await query.count()
        rows = await query.offset(pagination.offset).limit(pagination.limit)
        return rows, total

    @staticmethod
    async def create_one(data: dict[str, Any]) -> Category:
        """Create a category."""
        return await Category.create(**data)

    @staticmethod
    async def upsert(slug: str, data: dict[str, Any]) -> Category:
        """Create or update a category by slug."""
        category = await Category.get_or_none(slug=slug)
        if category is None:
            return await Category.create(slug=slug, **data)
        for key, value in data.items():
            setattr(category, key, value)
        await category.save()
        return category

    @staticmethod
    async def update(category_id: str, data: dict[str, Any]) -> Category | None:
        """Update a category by ID."""
        category = await Category.get_or_none(id=category_id)
        if category is None:
            return None
        for key, value in data.items():
            setattr(category, key, value)
        await category.save()
        return category
