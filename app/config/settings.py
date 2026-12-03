"""
Runtime settings for the AI newsroom crawler.

All secrets must be supplied through environment variables.
"""

from functools import lru_cache
from typing import Literal, Optional
from urllib.parse import ParseResult, quote, unquote, urlparse

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-driven application settings."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = Field(default="local", alias="APP_ENV")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    database_url: Optional[str] = Field(default=None, alias="DATABASE_URL")
    db_default_host: str = Field(default="localhost", alias="DB_DEFAULT_HOST")
    db_default_port: int = Field(default=5432, alias="DB_DEFAULT_PORT")
    db_default_user: str = Field(default="sk_scout", alias="DB_DEFAULT_USER")
    db_default_password: str = Field(default="sk_scout", alias="DB_DEFAULT_PASSWORD")
    db_default_database: str = Field(default="sk_scout", alias="DB_DEFAULT_DATABASE")
    db_ssl: Optional[bool] = Field(default=None, alias="DB_SSL")
    db_statement_cache_size: Optional[int] = Field(default=None, alias="DB_STATEMENT_CACHE_SIZE")
    db_manage_database: bool = Field(default=True, alias="DB_MANAGE_DATABASE")

    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")
    openai_api_key: Optional[str] = Field(default=None, alias="OPENAI_API_KEY")
    gemini_api_key: Optional[str] = Field(default=None, alias="GEMINI_API_KEY")
    media_root: str = Field(default="media", alias="MEDIA_ROOT")
    media_public_prefix: str = Field(default="/media", alias="MEDIA_PUBLIC_PREFIX")
    source_image_max_bytes: int = Field(default=10_000_000, alias="SOURCE_IMAGE_MAX_BYTES")
    source_image_max_per_article: int = Field(default=12, alias="SOURCE_IMAGE_MAX_PER_ARTICLE")
    metadata_backfill_batch_size: int = Field(default=25, alias="METADATA_BACKFILL_BATCH_SIZE")
    jwt_secret: str = Field(default="change-me", alias="JWT_SECRET")
    monthly_budget_usd: float = Field(default=50.0, alias="MONTHLY_BUDGET_USD")

    # Editorial pipeline tuning (audit 2026-12). All overridable via .env.
    routing_min_relevance: float = Field(default=60.0, alias="ROUTING_MIN_RELEVANCE")
    routing_min_impact: float = Field(default=40.0, alias="ROUTING_MIN_IMPACT")
    max_sources_per_draft: int = Field(default=5, alias="MAX_SOURCES_PER_DRAFT")
    auto_approve: bool = Field(default=False, alias="AUTO_APPROVE")
    auto_approve_min_overall: float = Field(default=75.0, alias="AUTO_APPROVE_MIN_OVERALL")
    review_required_categories_raw: str = Field(
        default="residency,visa,tax,insurance,legal,jobs",
        alias="REVIEW_REQUIRED_CATEGORIES",
    )
    use_source_images: bool = Field(default=False, alias="USE_SOURCE_IMAGES")

    # Event clustering (one draft = one event, not one category).
    max_drafts_per_run: int = Field(default=6, alias="MAX_DRAFTS_PER_RUN")
    cluster_use_embeddings: bool = Field(default=True, alias="CLUSTER_USE_EMBEDDINGS")
    cluster_embedding_threshold: float = Field(default=0.80, alias="CLUSTER_EMBEDDING_THRESHOLD")
    cluster_lexical_threshold: float = Field(default=0.5, alias="CLUSTER_LEXICAL_THRESHOLD")
    repeat_event_threshold: float = Field(default=0.6, alias="REPEAT_EVENT_THRESHOLD")
    repeat_event_window_hours: int = Field(default=72, alias="REPEAT_EVENT_WINDOW_HOURS")

    # Fast lane: official sources (trust >= OFFICIAL_SOURCE_MIN_TRUST) are auto-approved even in
    # sensitive categories when the fact check passed and the score is high enough.
    auto_approve_official: bool = Field(default=True, alias="AUTO_APPROVE_OFFICIAL")
    official_source_min_trust: int = Field(default=10, alias="OFFICIAL_SOURCE_MIN_TRUST")
    auto_approve_official_min_overall: float = Field(default=60.0, alias="AUTO_APPROVE_OFFICIAL_MIN_OVERALL")

    # E-mail notifications with one-click approve / reject links.
    smtp_host: Optional[str] = Field(default=None, alias="SMTP_HOST")
    smtp_port: int = Field(default=587, alias="SMTP_PORT")
    smtp_user: Optional[str] = Field(default=None, alias="SMTP_USER")
    smtp_password: Optional[str] = Field(default=None, alias="SMTP_PASSWORD")
    smtp_ssl: bool = Field(default=False, alias="SMTP_SSL")
    mail_from: Optional[str] = Field(default=None, alias="MAIL_FROM")
    # compact = short plain text with one link to the review queue (default);
    # full = HTML with one-click approve/reject links (use once the admin has HTTPS on a domain).
    email_digest_mode: Literal["compact", "full"] = Field(default="compact", alias="EMAIL_DIGEST_MODE")
    notify_emails_raw: str = Field(default="", alias="NOTIFY_EMAILS")
    public_base_url: str = Field(default="http://localhost:8000", alias="PUBLIC_BASE_URL")
    admin_base_url: str = Field(default="http://localhost:5173", alias="ADMIN_BASE_URL")
    email_action_ttl_hours: int = Field(default=72, alias="EMAIL_ACTION_TTL_HOURS")

    @property
    def notify_emails(self) -> list[str]:
        """Recipients of alerts and review e-mails (comma-separated in .env)."""
        return [item.strip() for item in self.notify_emails_raw.split(",") if item.strip()]

    # Fact verification by a second model.
    verify_enabled: bool = Field(default=True, alias="VERIFY_ENABLED")
    verify_model: str = Field(default="gpt-4.1", alias="VERIFY_MODEL")

    # Budget guard: stop LLM work when the month's spend reaches this share of MONTHLY_BUDGET_USD.
    budget_stop_ratio: float = Field(default=1.0, alias="BUDGET_STOP_RATIO")

    # Operations: alert webhook (Slack/Discord/Google Chat/n8n/Make compatible JSON POST).
    alert_webhook_url: Optional[str] = Field(default=None, alias="ALERT_WEBHOOK_URL")
    alert_failed_ratio: float = Field(default=0.25, alias="ALERT_FAILED_RATIO")

    # Integration key for WordPress -> SK Scout publication callbacks.
    integration_api_key: Optional[str] = Field(default=None, alias="INTEGRATION_API_KEY")
    # Public API: keep returning `approved` drafts for the current WordPress pull until
    # WordPress reports publications back; then set to false (only `published`).
    public_include_approved: bool = Field(default=True, alias="PUBLIC_INCLUDE_APPROVED")

    # Celery beat schedule, comma-separated HH:MM in Europe/Bratislava.
    crawl_times: str = Field(default="09:00", alias="CRAWL_TIMES")
    expose_api_docs: bool = Field(default=False, alias="EXPOSE_API_DOCS")

    @property
    def review_required_categories(self) -> list[str]:
        """Category slugs that always require human review (comma-separated in .env)."""
        return [item.strip() for item in self.review_required_categories_raw.split(",") if item.strip()]

    @field_validator("jwt_secret")
    @classmethod
    def reject_default_jwt_secret(cls, value: str, info) -> str:
        """Refuse to run outside local dev with the public default JWT secret."""
        app_env = (info.data or {}).get("app_env", "local")
        if app_env != "local" and (value == "change-me" or len(value) < 32):
            raise ValueError("JWT_SECRET must be set to a random value of at least 32 characters outside APP_ENV=local")
        return value
    admin_ui_origins: list[str] = Field(default=["http://staging.nguoiviet.sk:5173","http://localhost:5173", "http://46.62.174.202:5173"], alias="ADMIN_UI_ORIGINS")

    @field_validator("admin_ui_origins", mode="before")
    @classmethod
    def parse_admin_ui_origins(cls, value: object) -> list[str]:
        """Allow comma-separated CORS origins in the environment."""
        if value in (None, ""):
            return ["http://localhost:5173"]
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        return ["http://localhost:5173"]

    @property
    def _parsed_database_url(self) -> Optional[ParseResult]:
        """Return parsed DATABASE_URL when configured."""
        if not self.database_url:
            return None
        return urlparse(self.database_url)

    @property
    def database_host(self) -> str:
        """Return the configured PostgreSQL host."""
        parsed_url = self._parsed_database_url
        return parsed_url.hostname if parsed_url and parsed_url.hostname else self.db_default_host

    @property
    def database_port(self) -> int:
        """Return the configured PostgreSQL port."""
        parsed_url = self._parsed_database_url
        if parsed_url and parsed_url.port:
            return parsed_url.port
        return self.db_default_port

    @property
    def database_user(self) -> str:
        """Return the configured PostgreSQL user."""
        parsed_url = self._parsed_database_url
        if parsed_url and parsed_url.username:
            return unquote(parsed_url.username)
        return self.db_default_user

    @property
    def database_password(self) -> str:
        """Return the configured PostgreSQL password."""
        parsed_url = self._parsed_database_url
        if parsed_url and parsed_url.password:
            return unquote(parsed_url.password)
        return self.db_default_password

    @property
    def database_name(self) -> str:
        """Return the configured PostgreSQL database name."""
        parsed_url = self._parsed_database_url
        if parsed_url and parsed_url.path and parsed_url.path != "/":
            return unquote(parsed_url.path.lstrip("/"))
        return self.db_default_database

    @property
    def uses_managed_postgres(self) -> bool:
        """Return whether the configured host looks like a managed PostgreSQL service."""
        return "supabase" in self.database_host.lower()

    @property
    def use_database_ssl(self) -> bool:
        """Return whether asyncpg should require SSL for database connections."""
        if self.db_ssl is not None:
            return self.db_ssl
        return self.uses_managed_postgres

    @property
    def database_statement_cache_size(self) -> Optional[int]:
        """Return asyncpg statement cache size for the configured database."""
        if self.db_statement_cache_size is not None:
            return self.db_statement_cache_size
        if self.uses_managed_postgres or self.database_port == 6543:
            return 0
        return None

    @property
    def should_manage_database(self) -> bool:
        """Return whether setup scripts should create the PostgreSQL database."""
        return self.db_manage_database and not self.uses_managed_postgres

    @property
    def postgres_dsn(self) -> str:
        """Return asyncpg-compatible PostgreSQL connection URL."""
        user = quote(self.database_user)
        password = quote(self.database_password)
        database = quote(self.database_name)
        return (
            "postgres://"
            f"{user}:{password}"
            f"@{self.database_host}:{self.database_port}/{database}"
        )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()


settings = get_settings()
