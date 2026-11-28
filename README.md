# NguoiViet.sk AI Newsroom Crawler

FastAPI + Tortoise ORM + Celery scaffold for the v1 crawler plan.

## What This Project Does

This project is a crawler, review, and publishing backend for Vietnamese Slovakia news briefs.

The main workflow is:

1. Seed news categories and crawl sources.
2. Run the crawler manually or on the Celery schedule.
3. Review processed article drafts in the admin API or admin UI.
4. Approve, reject, or publish articles.
5. Serve approved or published articles through public API/feed endpoints.

## Local Setup

1. Create `.env` from `.env.example`.
2. Start the local services:

```bash
docker compose up --build
```

Use the `local-db` profile when you want Docker Compose to start the bundled PostgreSQL service. Without that profile, Compose starts Redis, the FastAPI app, Celery worker, and Celery beat, but not Postgres.

The FastAPI app runs at:

```text
http://localhost:8000
```

3. Initialize the database and run Aerich migrations in another terminal:

```bash
python scripts/init_database.py
```


## Environment Configuration

Use `.env.example` as the starting point for `.env`.

Important local settings:

```env
DATABASE_URL=
DB_DEFAULT_HOST=localhost
DB_DEFAULT_PORT=5432
DB_DEFAULT_USER=sk_scout
DB_DEFAULT_PASSWORD=sk_scout
DB_DEFAULT_DATABASE=sk_scout
DB_MANAGE_DATABASE=true
REDIS_URL=redis://localhost:6379/0
OPENAI_API_KEY=
GEMINI_API_KEY=
MEDIA_ROOT=media
MEDIA_PUBLIC_PREFIX=/media
SOURCE_IMAGE_MAX_BYTES=10000000
SOURCE_IMAGE_MAX_PER_ARTICLE=12
METADATA_BACKFILL_BATCH_SIZE=25
JWT_SECRET=change-me
MONTHLY_BUDGET_USD=50
APP_ENV=local
LOG_LEVEL=INFO
```

`OPENAI_API_KEY` is required for article classification and rewriting. `GEMINI_API_KEY` is required only when a processed article group has no valid source-provided image. Source and generated images are validated and saved under `MEDIA_ROOT`.

## Useful Commands

Start the full local stack:

```bash
docker compose --profile local-db up --build
```

Start the stack when you already have PostgreSQL running elsewhere:

```bash
docker compose up --build
```

Check that the app is running:

```bash
curl http://localhost:8000/health
```

After the database tables have been initialized, seed categories and sources:

```bash
docker compose exec app python -m app.db.seed --dry-run
docker compose exec app python -m app.db.seed
```

The seed command inserts the 13 categories from the project plan and 13 sources:
10 active RSS feeds from Teraz, SME, Aktuality, and STVR, plus 3 inactive planned
listing-page sources for the Interior Ministry, Slov-Lex, and Profesia. Listing-page
crawling is not implemented yet. Source trust scores are editable initial defaults.
Re-running the command skips existing category slugs and source URLs, preserving
editorial changes, disabled sources, IDs, and crawl timestamps. It does not run a
crawl, create tables, or apply migrations. Check feed reachability from the server
before starting the first crawl.

Category labels include classification scope within the 120-character limit and
are also displayed in the admin UI and public API. To apply updated seed wording
to categories that already exist, run:

```bash
docker compose exec app python -m app.db.seed --refresh-category-labels
```

This explicitly updates matching category labels and modification timestamps,
preserving their IDs, slugs, navigation groups, active flags, and all existing
source records. The default seed command continues to preserve existing labels.

Open the generated API docs:

```text
http://localhost:8000/docs
```

## Public Endpoints

- `GET /health`
- `GET /api/v1/articles`
- `GET /api/v1/articles/{slug}`
- `GET /api/v1/categories`
- `GET /api/v1/feeds/slovakia-hom-nay`
- `GET /api/v1/feeds/ticker`

Example:

```bash
curl http://localhost:8000/api/v1/articles
```

Filter by UTC creation date and cover-image presence:

```bash
curl "http://localhost:8000/api/v1/articles?date=2026-06-09&have_image=true"
```

Most API endpoints return a standard response wrapper:

```json
{
  "success": true,
  "message": "OK",
  "data": {},
  "meta": {
    "page": 1,
    "size": 20,
    "total": 0
  }
}
```

Errors use the same top-level shape:

```json
{
  "success": false,
  "message": "Article not found"
}
```

`GET /health` intentionally remains a raw infrastructure health check.

## Admin Usage

Admin API routes require a Bearer access token with the `admin` role.

Register a non-admin account:

```bash
curl -X POST http://localhost:8000/admin/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"viewer@example.com","password":"change-me-123","role":"viewer"}'
```

Register an admin account using the temporary bootstrap header:

```bash
curl -X POST http://localhost:8000/admin/auth/register \
  -H "Content-Type: application/json" \
  -H "X-User-Role: admin" \
  -d '{"email":"admin@example.com","password":"change-me-123","role":"admin"}'
```

After you have an admin access token, admin creation should use Bearer auth instead of the bootstrap header:

```bash
curl -X POST http://localhost:8000/admin/auth/register \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <admin-access-token>" \
  -d '{"email":"new-admin@example.com","password":"change-me-123","role":"admin"}'
```

Login:

```bash
curl -X POST http://localhost:8000/admin/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@example.com","password":"change-me-123"}'
```

Refresh tokens:

```bash
curl -X POST http://localhost:8000/admin/auth/refresh \
  -H "Content-Type: application/json" \
  -d '{"refresh_token":"<refresh-token>"}'
```

Admin endpoints:

- `POST /admin/auth/register`
- `POST /admin/auth/login`
- `POST /admin/auth/refresh`
- `POST /admin/auth/logout`
- `GET /admin/sources`
- `POST /admin/sources`
- `PATCH /admin/sources/{source_id}`
- `GET /admin/articles`
- `PATCH /admin/articles/{article_id}`
- `POST /admin/articles/{article_id}/approve`
- `POST /admin/articles/{article_id}/reject`
- `POST /admin/articles/{article_id}/publish`
- `POST /admin/crawl/run`
- `GET /admin/ui`

Run a crawl manually:

```bash
curl -X POST http://localhost:8000/admin/crawl/run \
  -H "Authorization: Bearer <admin-access-token>"
```

Open the admin UI:

```text
http://localhost:8000/admin/ui
```

## Background Jobs

Celery worker and Celery beat are included in Docker Compose.

Celery beat runs crawl cycles at:

- `09:00` Europe/Bratislava time
- `21:00` Europe/Bratislava time

The scheduled task is `app.workers.tasks.crawl_cycle`.

## Important Files

- `app/main.py` - FastAPI app setup, route registration, logging, and Tortoise initialization.
- `app/api/v1/articles.py` - Public article API.
- `app/api/v1/feeds.py` - Public feed API.
- `app/api/admin/review.py` - Admin review, approve, reject, and publish API.
- `app/api/admin/sources.py` - Admin source management API.
- `app/workers/celery_app.py` - Celery app and beat schedule.
- `app/workers/tasks.py` - Celery task definitions.
- `scripts/init_database.py` - Database creation and Aerich migration setup.
- `app/db/seed.py` - Repeatable category and source initialization command.
- `scripts/create_admin_user.py` - Admin user creation script.

## V1 Notes

- Deduplication is URL-hash only.
- Raw article content is private.
- Public APIs expose only approved or published processed articles.
- RSS crawling is implemented; sitemap and listing-page fetchers are scaffolded for the next iteration.
- OpenAI rewrite fails the candidate when `OPENAI_API_KEY` is not configured.
- Valid source-provided images are downloaded to persistent local media storage and attached to drafts.
