"""Download, validate, and persist source-provided article images."""

import asyncio
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx
from loguru import logger
from PIL import Image, UnidentifiedImageError
from uuid_extensions import uuid7

from app.config.settings import settings
from app.crawler.extractor import SourceImageCandidate
from app.models.article import ArticleRawImage


ALLOWED_IMAGE_FORMATS = {
    "GIF": ("image/gif", "gif"),
    "JPEG": ("image/jpeg", "jpg"),
    "PNG": ("image/png", "png"),
    "WEBP": ("image/webp", "webp"),
}


class SourceImageService:
    """Store verified source images in local persistent media storage."""

    @staticmethod
    async def store_candidates(
        raw_article_id: UUID | str,
        source_id: UUID | str,
        candidates: list[SourceImageCandidate],
    ) -> list[ArticleRawImage]:
        """Download and persist valid, unique source images."""
        existing_hashes = set(
            await ArticleRawImage.filter(raw_article_id=raw_article_id).values_list("content_hash", flat=True)
        )
        stored: list[ArticleRawImage] = []
        for candidate in candidates[: settings.source_image_max_per_article]:
            try:
                image_data = await SourceImageService._download_and_validate(candidate.resolved_url)
                if image_data["content_hash"] in existing_hashes:
                    continue
                image_id = uuid7()
                relative_path = Path("sources") / str(source_id) / f"{image_id}.{image_data['extension']}"
                absolute_path = Path(settings.media_root) / relative_path
                await asyncio.to_thread(SourceImageService._write_file, absolute_path, image_data["bytes"])
                image = await ArticleRawImage.create(
                    id=image_id,
                    raw_article_id=raw_article_id,
                    original_url=candidate.original_url,
                    resolved_url=image_data["resolved_url"],
                    local_path=relative_path.as_posix(),
                    public_url=f"{settings.media_public_prefix.rstrip('/')}/{relative_path.as_posix()}",
                    mime_type=image_data["mime_type"],
                    file_size=len(image_data["bytes"]),
                    width=image_data["width"],
                    height=image_data["height"],
                    alt_text=candidate.alt_text,
                    caption=candidate.caption,
                    position=len(stored),
                    content_hash=image_data["content_hash"],
                    is_cover=len(stored) == 0,
                )
                existing_hashes.add(image_data["content_hash"])
                stored.append(image)
            except Exception as exc:
                logger.warning("Skipping invalid source image {}: {}", candidate.resolved_url, exc)
        return stored

    @staticmethod
    async def _download_and_validate(url: str) -> dict[str, Any]:
        """Download a URL and return validated image bytes and metadata."""
        headers = {"User-Agent": "NguoiViet.sk crawler/1.0", "Accept": "image/*"}
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            async with client.stream("GET", url, headers=headers) as response:
                response.raise_for_status()
                content_length = int(response.headers.get("content-length", 0) or 0)
                if content_length > settings.source_image_max_bytes:
                    raise ValueError("Image exceeds configured size limit")
                chunks: list[bytes] = []
                size = 0
                async for chunk in response.aiter_bytes():
                    size += len(chunk)
                    if size > settings.source_image_max_bytes:
                        raise ValueError("Image exceeds configured size limit")
                    chunks.append(chunk)
                data = b"".join(chunks)
                resolved_url = str(response.url)

        try:
            with Image.open(BytesIO(data)) as image:
                image.verify()
            with Image.open(BytesIO(data)) as image:
                image_format = str(image.format or "").upper()
                width, height = image.size
        except (UnidentifiedImageError, OSError) as exc:
            raise ValueError("Response is not a valid image") from exc
        if image_format not in ALLOWED_IMAGE_FORMATS:
            raise ValueError(f"Unsupported image format: {image_format}")
        if width < 120 or height < 120:
            raise ValueError("Image is too small")
        mime_type, extension = ALLOWED_IMAGE_FORMATS[image_format]
        return {
            "bytes": data,
            "resolved_url": resolved_url,
            "content_hash": sha256(data).hexdigest(),
            "mime_type": mime_type,
            "extension": extension,
            "width": width,
            "height": height,
        }

    @staticmethod
    def _write_file(path: Path, data: bytes) -> None:
        """Write image bytes after creating the containing directory."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    @staticmethod
    def serialize(image: ArticleRawImage) -> dict[str, Any]:
        """Return provider-neutral source image metadata."""
        return {
            "id": str(image.id),
            "original_url": image.original_url,
            "resolved_url": image.resolved_url,
            "local_path": image.local_path,
            "public_url": image.public_url,
            "mime_type": image.mime_type,
            "file_size": image.file_size,
            "width": image.width,
            "height": image.height,
            "alt_text": image.alt_text,
            "caption": image.caption,
            "position": image.position,
            "is_cover": image.is_cover,
        }


source_image_service = SourceImageService()
