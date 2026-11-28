"""Increase LLM usage cost precision."""

from tortoise import BaseDBAsyncClient


async def upgrade(db: BaseDBAsyncClient) -> str:
    """Preserve LLM usage costs to eight decimal places."""
    return """
        ALTER TABLE "public"."llm_usage_logs"
            ALTER COLUMN "cost_usd" TYPE DECIMAL(14, 8);
    """


async def downgrade(db: BaseDBAsyncClient) -> str:
    """Restore LLM usage costs to four decimal places."""
    return """
        ALTER TABLE "public"."llm_usage_logs"
            ALTER COLUMN "cost_usd" TYPE DECIMAL(10, 4);
    """
