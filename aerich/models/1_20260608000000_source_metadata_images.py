"""Add source metadata and downloaded source images."""

from tortoise import BaseDBAsyncClient


async def upgrade(db: BaseDBAsyncClient) -> str:
    """Apply source metadata and image storage migration."""
    return """
        ALTER TABLE "public"."articles_raw"
            ADD COLUMN IF NOT EXISTS "source_categories" JSONB NOT NULL DEFAULT '[]'::JSONB,
            ADD COLUMN IF NOT EXISTS "source_tags" JSONB NOT NULL DEFAULT '[]'::JSONB,
            ADD COLUMN IF NOT EXISTS "metadata_extracted_at" TIMESTAMPTZ NULL;
        ALTER TABLE "public"."articles_processed"
            ADD COLUMN IF NOT EXISTS "source_images" JSONB NOT NULL DEFAULT '[]'::JSONB;
        CREATE TABLE IF NOT EXISTS "public"."article_raw_images" (
            "id" UUID NOT NULL PRIMARY KEY,
            "original_url" TEXT NOT NULL,
            "resolved_url" TEXT NOT NULL,
            "local_path" TEXT NOT NULL,
            "public_url" TEXT NOT NULL,
            "mime_type" VARCHAR(64) NOT NULL,
            "file_size" INT NOT NULL,
            "width" INT NOT NULL,
            "height" INT NOT NULL,
            "alt_text" TEXT NOT NULL DEFAULT '',
            "caption" TEXT NOT NULL DEFAULT '',
            "position" INT NOT NULL DEFAULT 0,
            "content_hash" VARCHAR(64) NOT NULL,
            "is_cover" BOOL NOT NULL DEFAULT FALSE,
            "created_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
            "raw_article_id" UUID NOT NULL REFERENCES "public"."articles_raw" ("id") ON DELETE CASCADE,
            CONSTRAINT "uid_article_raw_raw_art_45ec7d" UNIQUE ("raw_article_id", "content_hash")
        );
        CREATE INDEX IF NOT EXISTS "idx_article_raw_images_raw_article_id"
            ON "public"."article_raw_images" ("raw_article_id");
    """


async def downgrade(db: BaseDBAsyncClient) -> str:
    """Remove source metadata and image storage."""
    return """
        DROP TABLE IF EXISTS "public"."article_raw_images";
        ALTER TABLE "public"."articles_processed" DROP COLUMN IF EXISTS "source_images";
        ALTER TABLE "public"."articles_raw"
            DROP COLUMN IF EXISTS "metadata_extracted_at",
            DROP COLUMN IF EXISTS "source_tags",
            DROP COLUMN IF EXISTS "source_categories";
    """
