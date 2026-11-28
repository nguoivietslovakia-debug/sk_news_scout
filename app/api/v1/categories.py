"""Public category routes."""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.api.responses import pagination_meta, success_response
from app.repositories.category_repository import CategoryRepository
from app.schemas.category import CategoryResponse

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("")
async def list_categories() -> JSONResponse:
    """List active categories."""
    categories = await CategoryRepository.get_active()
    data = [
        CategoryResponse(
            id=category.id,
            slug=category.slug,
            label_vi=category.label_vi,
            navigation_group=category.navigation_group,
            active=category.active,
        )
        for category in categories
    ]
    return success_response(data, "Categories retrieved successfully", pagination_meta(1, len(data), len(data)))
