"""Shared constants and editorial rules for the crawler."""

from enum import Enum


class SourceType(str, Enum):
    """Supported crawl source types."""

    RSS = "rss"
    SITEMAP = "sitemap"
    LISTING_PAGE = "listing_page"


class Language(str, Enum):
    """Supported content languages."""

    SK = "sk"
    EN = "en"
    VI = "vi"


class CrawlFrequency(str, Enum):
    """Source crawl frequency settings."""

    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY_FIRST_WEEKDAY = "monthly_first_weekday"


class Weekday(str, Enum):
    """Weekday values used by source scheduling."""

    MONDAY = "monday"
    TUESDAY = "tuesday"
    WEDNESDAY = "wednesday"
    THURSDAY = "thursday"
    FRIDAY = "friday"
    SATURDAY = "saturday"
    SUNDAY = "sunday"


class ProcessedStatus(str, Enum):
    """Editorial workflow status for generated posts."""

    DRAFT = "draft"
    APPROVED = "approved"
    REJECTED = "rejected"
    PUBLISHED = "published"


class Priority(str, Enum):
    """Editorial priority for a processed article."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    HOT_NEWS = "hot_news"


class CrawlRunStatus(str, Enum):
    """Crawl run lifecycle status."""

    RUNNING = "running"
    SUCCESS = "success"
    PARTIAL_SUCCESS = "partial_success"
    FAILED = "failed"


class RawRoutingDecision(str, Enum):
    """Terminal routing decision for a raw article based on relevance score."""

    REJECT = "reject"
    ARCHIVE = "archive"
    HUMAN_REVIEW = "human_review"
    GENERATE_DRAFT = "generate_draft"


OPENAI_REWRITE_MODEL = "gpt-4.1-mini"
OPENAI_CLASSIFIER_MODEL = "gpt-4.1-mini"
OPENAI_EMBEDDING_MODEL = "text-embedding-3-small"
# Fact-check model: deliberately a different, stronger model than the writer.
OPENAI_VERIFY_MODEL = "gpt-4.1"
GEMINI_IMAGE_MODEL = "gemini-3.1-flash-image"
DEFAULT_REWRITE_LANGUAGE = Language.VI

MODEL_PRICING_USD_PER_1M_TOKENS: dict[str, dict[str, float]] = {
    OPENAI_CLASSIFIER_MODEL: {
        "input": 0.40,
        "cached_input": 0.10,
        "output": 1.60,
    },
    OPENAI_REWRITE_MODEL: {
        "input": 0.40,
        "cached_input": 0.10,
        "output": 1.60,
    },
    OPENAI_EMBEDDING_MODEL: {
        "input": 0.02,
    },
    OPENAI_VERIFY_MODEL: {
        "input": 2.00,
        "cached_input": 0.50,
        "output": 8.00,
    },
    GEMINI_IMAGE_MODEL: {
        "input": 0.50,
        "output_text": 3.00,
        "output_image": 60.00,
    },
}

BLACKLIST_KEYWORDS = [
    "celebrity gossip",
    "horoscope",
    "relationship drama",
    "clickbait",
    "rumor",
    "sensational",
    "bulvár",
    "horoskop",
    "dráma vzťahov",
    "klebety",
    "senzácia",
]

HIGH_PRIORITY_KEYWORDS = [
    "foreigners",
    "residence permit",
    "visa",
    "tax",
    "law",
    "inflation",
    "school",
    "health warning",
    "migration",
    "weather warning",
    "transport disruption",
    "energy",
    "traffic",
    "community emergency",
    "cudzinci",
    "povolenie na pobyt",
    "víza",
    "daň",
    "zákon",
    "inflácia",
    "škola",
    "zdravotné varovanie",
    "migrácia",
    "výstraha počasia",
    "doprava",
    "energie",
]

DAILY_NEWS_WATCHWORDS = [
    "slovakia",
    "government",
    "inflation",
    "transport",
    "weather warning",
    "healthcare",
    "economy",
    "schools",
    "energy",
    "traffic",
    "slovensko",
    "vláda",
    "inflácia",
    "doprava",
    "výstraha počasia",
    "zdravotníctvo",
    "ekonomika",
    "školy",
    "energie",
]

DEFAULT_IMAGE_METADATA = {
    "model": "fallback",
    "images": [
        {
            "img_location": "cover",
            "img_url": "/static/default-cover.png",
            "prompt": "Default category banner fallback",
        }
    ],
}
