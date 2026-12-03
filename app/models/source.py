"""Source model for crawlable feed, sitemap, and listing URLs."""

from tortoise import fields
from tortoise.models import Model
from uuid_extensions import uuid7

from app.config.constants import CrawlFrequency, Language, SourceType, Weekday


class Source(Model):
    """Crawlable website or feed endpoint."""

    class Meta:
        table = "sources"
        schema = "public"
        ordering = ["name"]

    id = fields.UUIDField(pk=True, default=uuid7)
    name = fields.CharField(max_length=255)
    url = fields.TextField()
    source_type = fields.CharEnumField(SourceType, default=SourceType.RSS)
    default_category = fields.CharField(max_length=64, default="")
    language = fields.CharEnumField(Language, default=Language.SK)
    crawl_frequency = fields.CharEnumField(CrawlFrequency, default=CrawlFrequency.DAILY)
    crawl_weekday = fields.CharEnumField(Weekday, null=True)
    trust_score = fields.IntField(default=5)
    active = fields.BooleanField(default=True)
    # Per-source crawl tuning (include_pattern, exclude_pattern, link_selector,
    # max_items, max_age_days) - see app/crawler/rss.py SourceConfig.
    config = fields.JSONField(default=dict)
    created_at = fields.DatetimeField(auto_now_add=True)
    last_crawled_at = fields.DatetimeField(null=True)
