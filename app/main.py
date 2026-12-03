"""FastAPI entrypoint for the NguoiViet.sk AI newsroom crawler."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from loguru import logger
from tortoise.contrib.fastapi import register_tortoise

from app.api.admin import audit, auth, budget, categories as admin_categories, crawl, raw_articles, review, sources, tips, users
from app.api.v1 import articles, categories as public_categories, email_actions, feeds, integrations
from app.config.settings import settings
from app.db.tortoise import TORTOISE_ORM


def create_app() -> FastAPI:
    """Create and configure the FastAPI app."""
    app = FastAPI(
        title="NguoiViet.sk AI Newsroom Crawler",
        description="Crawler, review, and public feed API for Vietnamese Slovakia news briefs.",
        version="1.0.0",
        # SECURITY: hide interactive docs and schema unless explicitly enabled.
        docs_url="/docs" if settings.expose_api_docs else None,
        redoc_url="/redoc" if settings.expose_api_docs else None,
        openapi_url="/openapi.json" if settings.expose_api_docs else None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.admin_ui_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Integration-Key"],
    )

    Path("logs").mkdir(exist_ok=True)
    Path(settings.media_root).mkdir(parents=True, exist_ok=True)
    logger.remove()
    logger.add("logs/app.log", rotation="1 day", retention="30 days", enqueue=True, level=settings.log_level)
    logger.add("logs/error.log", rotation="1 day", retention="90 days", enqueue=True, level="ERROR")

    app.include_router(articles.router, prefix="/api/v1")
    app.include_router(feeds.router, prefix="/api/v1")
    app.include_router(public_categories.router, prefix="/api/v1")
    app.include_router(integrations.router, prefix="/api/v1")
    app.include_router(email_actions.router, prefix="/api/v1")
    app.include_router(auth.router, prefix="/admin")
    app.include_router(sources.router, prefix="/admin")
    app.include_router(review.router, prefix="/admin")
    app.include_router(admin_categories.router, prefix="/admin")
    app.include_router(users.router, prefix="/admin")
    app.include_router(audit.router, prefix="/admin")
    app.include_router(budget.router, prefix="/admin")
    app.include_router(crawl.router, prefix="/admin")
    app.include_router(raw_articles.router, prefix="/admin")
    app.include_router(tips.router, prefix="/admin")
    app.mount(settings.media_public_prefix, StaticFiles(directory=settings.media_root), name="media")

    register_tortoise(
        app,
        config=TORTOISE_ORM,
        generate_schemas=False,
        add_exception_handlers=True,
    )

    @app.get("/health")
    async def health() -> dict[str, str]:
        """Health check endpoint."""
        return {"status": "ok"}

    return app


app = create_app()
