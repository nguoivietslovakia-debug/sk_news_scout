"""Gemini image generation and local media storage helpers."""

import asyncio
from dataclasses import dataclass
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from typing import Any
from uuid import UUID

from loguru import logger
from PIL import Image, UnidentifiedImageError
from uuid_extensions import uuid7

from app.config.constants import GEMINI_IMAGE_MODEL
from app.config.settings import settings
from app.crawler.rewriter import UsageMetadata
from app.services.llm_usage_service import llm_usage_service

try:
    from google import genai
    from google.genai import types as genai_types
except ModuleNotFoundError:  # pragma: no cover - exercised only in minimal local envs
    genai = None
    genai_types = None


ALLOWED_GENERATED_IMAGE_FORMATS = {
    "GIF": ("image/gif", "gif"),
    "JPEG": ("image/jpeg", "jpg"),
    "PNG": ("image/png", "png"),
    "WEBP": ("image/webp", "webp"),
}


class ImageGenerationError(RuntimeError):
    """Raised when Gemini cannot produce a valid persisted image."""


@dataclass
class GeneratedImageResult:
    """Validated generated image file and persistence metadata."""

    id: UUID
    model: str
    prompt: str
    prompt_hash: str
    local_path: str
    public_url: str
    mime_type: str
    file_size: int
    width: int
    height: int
    content_hash: str
    extension: str
    prompt_tokens: int
    completion_tokens: int
    cost_usd: Decimal

    @property
    def usage(self) -> UsageMetadata:
        """Return usage metadata for the budget ledger."""
        return UsageMetadata(
            model=self.model,
            prompt_hash=self.prompt_hash,
            prompt_tokens=self.prompt_tokens,
            completion_tokens=self.completion_tokens,
        )

    def database_payload(self, processed_article_id: UUID | str) -> dict[str, Any]:
        """Return normalized generated-image database fields."""
        return {
            "id": self.id,
            "processed_article_id": processed_article_id,
            "model": self.model,
            "prompt": self.prompt,
            "prompt_hash": self.prompt_hash,
            "local_path": self.local_path,
            "public_url": self.public_url,
            "mime_type": self.mime_type,
            "file_size": self.file_size,
            "width": self.width,
            "height": self.height,
            "content_hash": self.content_hash,
            "position": 0,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "cost_usd": self.cost_usd,
        }

    def source_image_snapshot(self) -> dict[str, Any]:
        """Return the processed article display snapshot."""
        return {
            "id": str(self.id),
            "generated_image_id": str(self.id),
            "image_origin": "generated",
            "original_url": "",
            "resolved_url": "",
            "local_path": self.local_path,
            "public_url": self.public_url,
            "mime_type": self.mime_type,
            "file_size": self.file_size,
            "width": self.width,
            "height": self.height,
            "alt_text": "",
            "caption": "",
            "position": 0,
            "is_cover": True,
        }

    def historical_metadata(self) -> dict[str, Any]:
        """Return backward-compatible generated image metadata."""
        return {
            "model": self.model,
            "images": [
                {
                    "generated_image_id": str(self.id),
                    "img_location": "cover",
                    "img_url": self.public_url,
                    "local_path": self.local_path,
                    "prompt": self.prompt,
                }
            ],
        }


class ImageGenerator:
    """Generate exactly one Gemini image and save it to local media."""

    def __init__(self) -> None:
        """Initialize the optional Gemini client."""
        self.client = genai.Client(api_key=settings.gemini_api_key) if settings.gemini_api_key and genai else None

    async def generate_image(
        self,
        prompt: str,
        processed_article_id: UUID | str,
        correlation_id: UUID | None = None,
    ) -> GeneratedImageResult:
        """Generate, validate, and persist one image for a processed article."""
        if not prompt.strip():
            raise ImageGenerationError("OpenAI did not return an image prompt")
        if self.client is None or genai_types is None:
            raise ImageGenerationError("Gemini client is not configured")

        prompt_hash = sha256(prompt.encode("utf-8")).hexdigest()
        attempt = await llm_usage_service.start_attempt(
            correlation_id=correlation_id or uuid7(),
            model=GEMINI_IMAGE_MODEL,
            operation="image_generation",
            provider="gemini",
            prompt_hash=prompt_hash,
        )
        try:
            response = await asyncio.to_thread(self._generate_one_image, prompt)
        except Exception as exc:
            await llm_usage_service.fail_attempt(attempt, exc)
            raise ImageGenerationError("Gemini image generation failed") from exc

        usage = getattr(response, "usage_metadata", None)
        prompt_tokens = getattr(usage, "prompt_token_count", 0) if usage else 0
        completion_tokens = getattr(usage, "candidates_token_count", 0) if usage else 0
        finalized_usage = await llm_usage_service.finalize_attempt(
            attempt,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            token_details=self._gemini_token_details(usage),
            provider_response_id=str(getattr(response, "response_id", "") or "") or None,
        )
        try:
            generated_bytes = self._first_image_bytes(response)
            generated = {"bytes": generated_bytes}
            validated = self._validate_image(generated["bytes"])
            image_id = uuid7()
            relative_path = Path("generated") / str(processed_article_id) / f"{image_id}.{validated['extension']}"
            absolute_path = Path(settings.media_root) / relative_path
            await asyncio.to_thread(self._write_file, absolute_path, generated["bytes"])
        except ImageGenerationError:
            raise
        except Exception as exc:
            raise ImageGenerationError("Gemini image generation failed") from exc

        return GeneratedImageResult(
            id=image_id,
            model=GEMINI_IMAGE_MODEL,
            prompt=prompt,
            prompt_hash=prompt_hash,
            local_path=relative_path.as_posix(),
            public_url=f"{settings.media_public_prefix.rstrip('/')}/{relative_path.as_posix()}",
            mime_type=validated["mime_type"],
            file_size=len(generated["bytes"]),
            width=validated["width"],
            height=validated["height"],
            content_hash=sha256(generated["bytes"]).hexdigest(),
            extension=validated["extension"],
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_usd=finalized_usage.cost_usd,
        )

    def _generate_one_image(self, prompt: str) -> Any:
        """Call Gemini and return the complete provider response."""
        if self.client is None or genai_types is None:
            raise ImageGenerationError("Gemini client is not configured")
        response = self.client.models.generate_content(
            model=GEMINI_IMAGE_MODEL,
            contents=[prompt],
            config=genai_types.GenerateContentConfig(
                response_modalities=["TEXT", "IMAGE"],
                image_config=genai_types.ImageConfig(
                    aspect_ratio="16:9",
                    image_size="1K",
                ),
            ),
        )
        return response

    @staticmethod
    def _gemini_token_details(usage: object | None) -> dict[str, int]:
        """Return Gemini modality token counts used for pricing."""
        if usage is None:
            return {}
        details = {
            "input_tokens": getattr(usage, "prompt_token_count", 0),
            "thinking_tokens": getattr(usage, "thoughts_token_count", 0),
        }
        modality_tokens: dict[str, int] = {}
        for item in getattr(usage, "candidates_tokens_details", []) or []:
            modality = getattr(item, "modality", "")
            value = getattr(modality, "value", modality)
            modality_tokens[str(value).lower()] = int(getattr(item, "token_count", 0) or 0)
        if modality_tokens:
            details["output_text_tokens"] = modality_tokens.get("text", 0)
            details["output_image_tokens"] = modality_tokens.get("image", 0)
        return details

    @staticmethod
    def _first_image_bytes(response: Any) -> bytes:
        """Extract the first inline image bytes from a Gemini response."""
        for part in getattr(response, "parts", []) or []:
            inline_data = getattr(part, "inline_data", None)
            if inline_data and getattr(inline_data, "data", None):
                return inline_data.data

        finish_reasons = ImageGenerator._finish_reasons(response)
        logger.warning("Gemini image response did not include image bytes; finish_reasons={}", finish_reasons)
        detail = f"; finish reasons: {', '.join(finish_reasons)}" if finish_reasons else ""
        raise ImageGenerationError(f"Gemini response did not include image bytes{detail}")

    @staticmethod
    def _finish_reasons(response: Any) -> list[str]:
        """Return candidate finish reasons without exposing response content."""
        finish_reasons: list[str] = []
        for candidate in getattr(response, "candidates", []) or []:
            finish_reason = getattr(candidate, "finish_reason", None)
            if finish_reason is None:
                continue
            value = getattr(finish_reason, "value", finish_reason)
            normalized = str(value).strip()
            if normalized and normalized not in finish_reasons:
                finish_reasons.append(normalized)
        return finish_reasons

    @staticmethod
    def _validate_image(data: bytes) -> dict[str, Any]:
        """Return decoded metadata for supported generated image bytes."""
        if len(data) > settings.source_image_max_bytes:
            raise ImageGenerationError("Generated image exceeds configured size limit")
        try:
            with Image.open(BytesIO(data)) as image:
                image.verify()
            with Image.open(BytesIO(data)) as image:
                image_format = str(image.format or "").upper()
                width, height = image.size
        except (UnidentifiedImageError, OSError) as exc:
            raise ImageGenerationError("Gemini returned invalid image bytes") from exc
        if image_format not in ALLOWED_GENERATED_IMAGE_FORMATS:
            raise ImageGenerationError(f"Unsupported generated image format: {image_format}")
        mime_type, extension = ALLOWED_GENERATED_IMAGE_FORMATS[image_format]
        return {"mime_type": mime_type, "extension": extension, "width": width, "height": height}

    @staticmethod
    def _write_file(path: Path, data: bytes) -> None:
        """Write generated image bytes to persistent local media."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    @staticmethod
    async def delete_file(local_path: str) -> None:
        """Delete a generated file after failed database persistence."""
        absolute_path = Path(settings.media_root) / local_path
        await asyncio.to_thread(absolute_path.unlink, missing_ok=True)


image_generator = ImageGenerator()
