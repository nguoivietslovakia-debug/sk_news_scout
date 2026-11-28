"""Add aggregate LLM usage tracking and step details."""

from tortoise import BaseDBAsyncClient


async def upgrade(db: BaseDBAsyncClient) -> str:
    """Add aggregate tracking fields while preserving historical rows."""
    return """
        ALTER TABLE "public"."llm_usage_logs"
            ADD COLUMN "correlation_id" UUID,
            ADD COLUMN "operations" JSONB NOT NULL DEFAULT '[]'::JSONB,
            ADD COLUMN "status" VARCHAR(32) NOT NULL DEFAULT 'started',
            ADD COLUMN "pricing_status" VARCHAR(32) NOT NULL DEFAULT 'unavailable',
            ADD COLUMN "usage_details" JSONB NOT NULL DEFAULT '[]'::JSONB,
            ADD COLUMN "updated_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP;

        UPDATE "public"."llm_usage_logs"
        SET
            "correlation_id" = "id",
            "operations" = '["legacy"]'::JSONB,
            "status" = 'completed',
            "pricing_status" = CASE WHEN "cost_usd" > 0 THEN 'exact' ELSE 'missing' END,
            "usage_details" = jsonb_build_array(
                jsonb_build_object(
                    'attempt_id', "id"::TEXT,
                    'operation', 'legacy',
                    'provider', CASE
                        WHEN "model" LIKE 'gpt%' THEN 'openai'
                        WHEN "model" LIKE 'gemini%' THEN 'gemini'
                        ELSE 'unknown'
                    END,
                    'status', 'completed',
                    'prompt_hash', "prompt_hash",
                    'prompt_tokens', "prompt_tokens",
                    'completion_tokens', "completion_tokens",
                    'token_details', jsonb_build_object(
                        'input_tokens', "prompt_tokens",
                        'output_tokens', "completion_tokens"
                    ),
                    'cost_usd', "cost_usd"::TEXT,
                    'pricing_status', CASE WHEN "cost_usd" > 0 THEN 'exact' ELSE 'missing' END,
                    'started_at', "created_at"::TEXT,
                    'finished_at', "created_at"::TEXT
                )
            );

        ALTER TABLE "public"."llm_usage_logs"
            ALTER COLUMN "correlation_id" SET NOT NULL;
        ALTER TABLE "public"."llm_usage_logs"
            ADD CONSTRAINT "uid_llm_usage_correlation_model" UNIQUE ("correlation_id", "model");

        ALTER TABLE "public"."budget_ledger"
            ALTER COLUMN "openai_usd" TYPE DECIMAL(14, 8),
            ALTER COLUMN "gemini_usd" TYPE DECIMAL(14, 8);
    """


async def downgrade(db: BaseDBAsyncClient) -> str:
    """Remove aggregate LLM usage fields."""
    return """
        ALTER TABLE "public"."llm_usage_logs"
            DROP CONSTRAINT IF EXISTS "uid_llm_usage_correlation_model";
        ALTER TABLE "public"."llm_usage_logs"
            DROP COLUMN IF EXISTS "updated_at",
            DROP COLUMN IF EXISTS "usage_details",
            DROP COLUMN IF EXISTS "pricing_status",
            DROP COLUMN IF EXISTS "status",
            DROP COLUMN IF EXISTS "operations",
            DROP COLUMN IF EXISTS "correlation_id";
        ALTER TABLE "public"."budget_ledger"
            ALTER COLUMN "openai_usd" TYPE DECIMAL(10, 4),
            ALTER COLUMN "gemini_usd" TYPE DECIMAL(10, 4);
    """
