"""Add raw routing decisioning fields and processed recommendation metadata."""

from tortoise import BaseDBAsyncClient


async def upgrade(db: BaseDBAsyncClient) -> str:
    """Add routing and recommendation metadata fields with backward-compatible defaults."""
    return """
        ALTER TABLE "public"."articles_raw"
            ADD COLUMN IF NOT EXISTS "routing_decision" VARCHAR(32),
            ADD COLUMN IF NOT EXISTS "routing_score" DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS "routing_score_payload" JSONB;

        ALTER TABLE "public"."articles_processed"
            ADD COLUMN IF NOT EXISTS "recommendation_what_happened" TEXT,
            ADD COLUMN IF NOT EXISTS "recommendation_impact" TEXT,
            ADD COLUMN IF NOT EXISTS "recommendation_publish" VARCHAR(32),
            ADD COLUMN IF NOT EXISTS "recommendation_reason" TEXT;
    """


async def downgrade(db: BaseDBAsyncClient) -> str:
    """Remove routing and recommendation metadata fields."""
    return """
        ALTER TABLE "public"."articles_raw"
            DROP COLUMN IF EXISTS "routing_decision",
            DROP COLUMN IF EXISTS "routing_score",
            DROP COLUMN IF EXISTS "routing_score_payload";

        ALTER TABLE "public"."articles_processed"
            DROP COLUMN IF EXISTS "recommendation_what_happened",
            DROP COLUMN IF EXISTS "recommendation_impact",
            DROP COLUMN IF EXISTS "recommendation_publish",
            DROP COLUMN IF EXISTS "recommendation_reason";
    """
