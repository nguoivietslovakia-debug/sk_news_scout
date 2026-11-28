"""Raw and processed article models."""

from tortoise import fields
from tortoise.models import Model
from uuid_extensions import uuid7

from app.config.constants import DEFAULT_REWRITE_LANGUAGE, Language, Priority, ProcessedStatus, RawRoutingDecision


class ArticleRaw(Model):
    """Original article content discovered from a source."""

    class Meta:
        table = "articles_raw"
        schema = "public"
        ordering = ["-fetched_at"]

    id = fields.UUIDField(pk=True, default=uuid7)
    source = fields.ForeignKeyField("models.Source", related_name="raw_articles", on_delete=fields.CASCADE)
    original_url = fields.TextField()
    url_hash = fields.CharField(max_length=64, unique=True)
    title_original = fields.TextField()
    text_original = fields.TextField()
    raw_html = fields.TextField(null=True)
    source_categories = fields.JSONField(default=list)
    source_tags = fields.JSONField(default=list)
    metadata_extracted_at = fields.DatetimeField(null=True)
    language = fields.CharEnumField(Language, default=Language.SK)
    published_at = fields.DatetimeField(null=True)
    fetched_at = fields.DatetimeField(auto_now_add=True)
    crawl_run = fields.ForeignKeyField("models.CrawlRun", related_name="raw_articles", null=True, on_delete=fields.SET_NULL)
    routing_decision = fields.CharEnumField(RawRoutingDecision, null=True)
    routing_score = fields.FloatField(null=True)
    routing_score_payload = fields.JSONField(null=True)
    rewrite_failure_reason = fields.TextField(null=True)


class ArticleRawImage(Model):
    """Verified source-provided image downloaded for a raw article."""

    class Meta:
        table = "article_raw_images"
        schema = "public"
        unique_together = (("raw_article", "content_hash"),)
        ordering = ["position", "created_at"]

    id = fields.UUIDField(pk=True, default=uuid7)
    raw_article = fields.ForeignKeyField("models.ArticleRaw", related_name="source_images", on_delete=fields.CASCADE)
    original_url = fields.TextField()
    resolved_url = fields.TextField()
    local_path = fields.TextField()
    public_url = fields.TextField()
    mime_type = fields.CharField(max_length=64)
    file_size = fields.IntField()
    width = fields.IntField()
    height = fields.IntField()
    alt_text = fields.TextField(default="")
    caption = fields.TextField(default="")
    position = fields.IntField(default=0)
    content_hash = fields.CharField(max_length=64)
    is_cover = fields.BooleanField(default=False)
    created_at = fields.DatetimeField(auto_now_add=True)


class ArticleProcessed(Model):
    """AI-generated post created from one or more raw articles."""

    class Meta:
        table = "articles_processed"
        schema = "public"
        ordering = ["-created_at"]

    id = fields.UUIDField(pk=True, default=uuid7)
    language = fields.CharEnumField(Language, default=DEFAULT_REWRITE_LANGUAGE)
    title = fields.TextField()
    summary = fields.TextField()
    content = fields.TextField()
    images_generated = fields.JSONField(default=dict)
    source_images = fields.JSONField(default=list)
    categories = fields.JSONField(default=list)
    tags = fields.JSONField(default=list)
    priority = fields.CharEnumField(Priority, default=Priority.MEDIUM)
    needs_human_review = fields.BooleanField(default=True)
    status = fields.CharEnumField(ProcessedStatus, default=ProcessedStatus.DRAFT)
    slug = fields.CharField(max_length=120, unique=True)
    scores = fields.JSONField(default=dict)
    seo_title = fields.TextField(null=True)
    seo_description = fields.TextField(null=True)
    flags = fields.JSONField(default=list)
    created_at = fields.DatetimeField(auto_now_add=True)
    published_at = fields.DatetimeField(null=True)
    recommendation_what_happened = fields.TextField(null=True)
    recommendation_impact = fields.TextField(null=True)
    recommendation_publish = fields.CharField(max_length=32, null=True)
    recommendation_reason = fields.TextField(null=True)


class ArticleGeneratedImage(Model):
    """Gemini-generated image persisted for one processed article."""

    class Meta:
        table = "article_generated_images"
        schema = "public"
        ordering = ["position", "created_at"]

    id = fields.UUIDField(pk=True, default=uuid7)
    processed_article = fields.ForeignKeyField(
        "models.ArticleProcessed",
        related_name="generated_images",
        on_delete=fields.CASCADE,
    )
    model = fields.CharField(max_length=120)
    prompt = fields.TextField()
    prompt_hash = fields.CharField(max_length=64)
    local_path = fields.TextField()
    public_url = fields.TextField()
    mime_type = fields.CharField(max_length=64)
    file_size = fields.IntField()
    width = fields.IntField()
    height = fields.IntField()
    content_hash = fields.CharField(max_length=64)
    position = fields.IntField(default=0)
    prompt_tokens = fields.IntField(default=0)
    completion_tokens = fields.IntField(default=0)
    cost_usd = fields.DecimalField(max_digits=14, decimal_places=8, default=0)
    created_at = fields.DatetimeField(auto_now_add=True)


class ArticleProcessedSource(Model):
    """Join table linking processed posts to raw source articles."""

    class Meta:
        table = "article_processed_sources"
        schema = "public"
        unique_together = (("processed_article", "raw_article"),)
        ordering = ["created_at"]

    id = fields.UUIDField(pk=True, default=uuid7)
    processed_article = fields.ForeignKeyField(
        "models.ArticleProcessed",
        related_name="source_links",
        on_delete=fields.CASCADE,
    )
    raw_article = fields.ForeignKeyField("models.ArticleRaw", related_name="processed_links", on_delete=fields.CASCADE)
    source_role = fields.CharField(max_length=32, default="primary")
    created_at = fields.DatetimeField(auto_now_add=True)
