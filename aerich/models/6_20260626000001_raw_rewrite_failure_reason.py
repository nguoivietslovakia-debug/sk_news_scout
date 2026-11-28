"""Add rewrite_failure_reason field to articles_raw for terminal rewrite outcome evidence."""

from tortoise import BaseDBAsyncClient


async def upgrade(db: BaseDBAsyncClient) -> str:
    """Add rewrite_failure_reason to articles_raw for explicit failure evidence (VAL-ROUTING-009, VAL-CROSS-002)."""
    return """
        ALTER TABLE "public"."articles_raw"
            ADD COLUMN IF NOT EXISTS "rewrite_failure_reason" TEXT;
    """


async def downgrade(db: BaseDBAsyncClient) -> str:
    """Remove rewrite_failure_reason from articles_raw."""
    return """
        ALTER TABLE "public"."articles_raw"
            DROP COLUMN IF EXISTS "rewrite_failure_reason";
    """
