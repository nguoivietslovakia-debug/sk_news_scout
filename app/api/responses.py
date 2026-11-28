"""Response helpers for consistent API envelopes."""

from typing import Any, Optional

from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from app.schemas.common import ErrorResponse, PaginationMeta, SuccessResponse


def success_response(data: Any, message: str = "OK", meta: Optional[dict[str, Any]] = None) -> JSONResponse:
    """Return a standardized success response."""
    payload = SuccessResponse[Any](message=message, data=data, meta=meta)
    encoded_payload = jsonable_encoder(payload, exclude_none=True)
    return JSONResponse(status_code=200, content=encoded_payload)


def error_response(message: str, status_code: int) -> JSONResponse:
    """Return a standardized error response."""
    payload = ErrorResponse(message=message)
    return JSONResponse(status_code=status_code, content=jsonable_encoder(payload))


def pagination_meta(page: int, size: int, total: int) -> dict[str, int]:
    """Return pagination metadata as a serializable dictionary."""
    return PaginationMeta(page=page, size=size, total=total).model_dump()
