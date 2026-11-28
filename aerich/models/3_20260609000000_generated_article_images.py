"""Add normalized generated article images."""

from tortoise import BaseDBAsyncClient


async def upgrade(db: BaseDBAsyncClient) -> str:
    """Create generated image provenance storage."""
    return """
        CREATE TABLE IF NOT EXISTS "public"."article_generated_images" (
            "id" UUID NOT NULL PRIMARY KEY,
            "model" VARCHAR(120) NOT NULL,
            "prompt" TEXT NOT NULL,
            "prompt_hash" VARCHAR(64) NOT NULL,
            "local_path" TEXT NOT NULL,
            "public_url" TEXT NOT NULL,
            "mime_type" VARCHAR(64) NOT NULL,
            "file_size" INT NOT NULL,
            "width" INT NOT NULL,
            "height" INT NOT NULL,
            "content_hash" VARCHAR(64) NOT NULL,
            "position" INT NOT NULL DEFAULT 0,
            "prompt_tokens" INT NOT NULL DEFAULT 0,
            "completion_tokens" INT NOT NULL DEFAULT 0,
            "cost_usd" DECIMAL(14, 8) NOT NULL DEFAULT 0,
            "created_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
            "processed_article_id" UUID NOT NULL
                REFERENCES "public"."articles_processed" ("id") ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS "idx_generated_images_processed_article_id"
            ON "public"."article_generated_images" ("processed_article_id");
    """


async def downgrade(db: BaseDBAsyncClient) -> str:
    """Remove generated image provenance storage."""
    return """
        DROP TABLE IF EXISTS "public"."article_generated_images";
    """
