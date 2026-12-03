"""Source API schemas."""

import re
from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.config.constants import CrawlFrequency, Language, SourceType, Weekday


def _validate_source_config(config: Optional[dict]) -> Optional[dict]:
    """Reject unknown keys and invalid regexes in source crawl config."""
    if config is None:
        return None
    allowed = {"include_pattern", "exclude_pattern", "link_selector", "max_items", "max_age_days", "images_allowed", "image_credit"}
    unknown = set(config) - allowed
    if unknown:
        raise ValueError(f"Unknown config keys: {sorted(unknown)}; allowed: {sorted(allowed)}")
    for key in ("include_pattern", "exclude_pattern"):
        if config.get(key):
            re.compile(str(config[key]))
    for key in ("max_items", "max_age_days"):
        if key in config and not (isinstance(config[key], int) and 1 <= config[key] <= 200):
            raise ValueError(f"{key} must be an integer between 1 and 200")
    if "images_allowed" in config and not isinstance(config["images_allowed"], bool):
        raise ValueError("images_allowed must be true or false")
    if "image_credit" in config and not (isinstance(config["image_credit"], str) and len(config["image_credit"]) <= 80):
        raise ValueError("image_credit must be text of at most 80 characters")
    return config


class SourceCreateRequest(BaseModel):
    """Request payload for creating a crawl source."""

    name: str = Field(..., min_length=1, max_length=255)
    url: str = Field(..., min_length=1)
    source_type: SourceType = SourceType.RSS
    default_category: str = Field(default="", max_length=64)
    language: Language = Language.SK
    crawl_frequency: CrawlFrequency = CrawlFrequency.DAILY
    crawl_weekday: Optional[Weekday] = None
    trust_score: int = Field(default=5, ge=0, le=10)
    active: bool = True
    config: dict = Field(default_factory=dict)

    @field_validator("config")
    @classmethod
    def validate_config(cls, config: dict) -> dict:
        """Validate crawl config keys and regexes."""
        return _validate_source_config(config) or {}

    @field_validator("crawl_weekday")
    @classmethod
    def validate_weekday(cls, crawl_weekday: Optional[Weekday], info: object) -> Optional[Weekday]:
        """Daily sources must not require a weekday."""
        values = getattr(info, "data", {})
        if values.get("crawl_frequency") == CrawlFrequency.DAILY:
            return None
        return crawl_weekday


class SourceUpdateRequest(BaseModel):
    """Request payload for updating a crawl source."""

    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    url: Optional[str] = Field(default=None, min_length=1)
    source_type: Optional[SourceType] = None
    default_category: Optional[str] = Field(default=None, max_length=64)
    language: Optional[Language] = None
    crawl_frequency: Optional[CrawlFrequency] = None
    crawl_weekday: Optional[Weekday] = None
    trust_score: Optional[int] = Field(default=None, ge=0, le=10)
    active: Optional[bool] = None
    config: Optional[dict] = None

    @field_validator("config")
    @classmethod
    def validate_config(cls, config: Optional[dict]) -> Optional[dict]:
        """Validate crawl config keys and regexes."""
        return _validate_source_config(config)


class SourceResponse(BaseModel):
    """Source response schema."""

    id: UUID
    name: str
    url: str
    source_type: SourceType
    default_category: str
    language: Language
    crawl_frequency: CrawlFrequency
    crawl_weekday: Optional[Weekday]
    trust_score: int
    active: bool
    config: dict = Field(default_factory=dict)
    created_at: datetime
    last_crawled_at: Optional[datetime]

    model_config = {"from_attributes": True}
