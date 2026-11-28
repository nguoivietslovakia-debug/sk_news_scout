"""Source API schemas."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.config.constants import CrawlFrequency, Language, SourceType, Weekday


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
    created_at: datetime
    last_crawled_at: Optional[datetime]

    model_config = {"from_attributes": True}
