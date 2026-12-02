"""Add per-source crawl configuration (audit 2026-12)."""

from tortoise import BaseDBAsyncClient


async def upgrade(db: BaseDBAsyncClient) -> str:
    """Add JSON config column to sources for sitemap/listing-page tuning."""
    return """
        ALTER TABLE "public"."sources"
            ADD COLUMN IF NOT EXISTS "config" JSONB NOT NULL DEFAULT '{}'::jsonb;
    """


async def downgrade(db: BaseDBAsyncClient) -> str:
    """Remove sources.config."""
    return """
        ALTER TABLE "public"."sources"
            DROP COLUMN IF EXISTS "config";
    """
