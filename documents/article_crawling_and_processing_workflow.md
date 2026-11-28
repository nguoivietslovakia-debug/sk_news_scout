# Article Crawling And Processing Workflow

## Summary

The system crawls configured RSS sources, extracts full article content and source-provided images, classifies new raw articles with OpenAI, groups accepted articles by editorial category, and asks OpenAI to create one Vietnamese processed draft for each category group.

The most important current behavior is:

> Articles are combined by their OpenAI-assigned editorial category, not by whether they describe the same story or event.

For example, every accepted article classified as `health` during one crawl cycle is sent together to OpenAI to create one `health` catch-up article.

## End-To-End Workflow

```mermaid
flowchart TB
    A["Celery schedule or manual run"] --> B["Select active, due sources"]
    B --> C["Read RSS feeds"]
    C --> D["Normalize and deduplicate URLs"]
    D --> E["Fetch each article page"]
    E --> F["Extract text, metadata, and image candidates"]
    F --> G["Save articles_raw and article_raw_images"]
    G --> H["Load active categories from PostgreSQL"]
    H --> I["OpenAI batch classification"]
    I --> J["Reject or score articles"]
    J --> K["Group accepted articles by category"]
    K --> L["OpenAI combines each category group"]
    L --> M["Use source images or generate one Gemini cover"]
    M --> N["Save articles_processed draft"]
    N --> O["Admin Review Queue"]
```

## Step 1: Start A Crawl Cycle

A crawl starts automatically through Celery Beat or manually through the admin API.

The automatic crawler runs at:

- 09:00 Europe/Bratislava time.
- 21:00 Europe/Bratislava time.

Example input:

```text
Current time: 09:00 Europe/Bratislava
Task: app.workers.tasks.crawl_cycle
triggered_by: "beat"
```

Example result:

```json
{
  "crawl_run_id": "019...",
  "stats": {
    "sources_seen": 5,
    "sources_due": 3,
    "candidates": 20,
    "duplicates": 12,
    "raw_created": 8,
    "drafted": 3
  }
}
```

Codebase locations:

- Schedule: `app/workers/celery_app.py`
- Celery task: `app/workers/tasks.py`
- Manual endpoint `POST /admin/crawl/run`: `app/api/admin/crawl.py`
- Main pipeline: `app/services/crawler_pipeline_service.py`

The manual admin endpoint runs the complete crawl inside the API request. It does not submit a background Celery task.

## Step 2: Select Sources That Are Due

The system loads every active source and checks its configured crawl frequency.

Example source input:

```json
{
  "name": "Slovak Government News",
  "url": "https://example.sk/rss",
  "source_type": "rss",
  "language": "sk",
  "crawl_frequency": "daily",
  "trust_score": 8,
  "active": true,
  "last_crawled_at": "2026-06-08T09:00:00Z"
}
```

Example result:

```text
The source is active.
It has not been crawled on June 9.
Therefore, it is due and will be crawled.
```

Supported source frequencies:

- `daily`
- `weekly`
- `monthly_first_weekday`

Codebase locations:

- Source model: `app/models/source.py`
- Due-source check: `app/services/source_schedule_service.py`
- Active-source loading: `app/repositories/source_repository.py`
- Pipeline source loop: `app/services/crawler_pipeline_service.py`

## Step 3: Read Article Candidates From RSS

Currently, only RSS sources are fully implemented. Sitemap and listing-page source types return no candidates.

Example RSS input:

```xml
<item>
  <title>New residence rules take effect in Slovakia</title>
  <link>https://example.sk/residence-rules</link>
  <pubDate>Tue, 09 Jun 2026 08:00:00 GMT</pubDate>
  <description>New rules will affect foreign residents...</description>
</item>
```

Resulting candidate:

```json
{
  "url": "https://example.sk/residence-rules",
  "title": "New residence rules take effect in Slovakia",
  "published_at": "2026-06-09T08:00:00",
  "summary": "New rules will affect foreign residents..."
}
```

At this stage, the system has only discovered the URL. It has not extracted the complete article.

Codebase locations:

- RSS candidate model and parser: `app/crawler/rss.py`
- Source-type selection: `app/services/crawler_pipeline_service.py`

## Step 4: Normalize And Deduplicate The URL

Before downloading an article, the URL is normalized and hashed.

Example input:

```text
https://example.sk/residence-rules?utm_source=facebook
```

Example normalized result:

```text
https://example.sk/residence-rules
```

The normalized URL is hashed. If the hash already exists in `articles_raw`, the candidate is skipped.

Example duplicate result:

```json
{
  "duplicate": true,
  "raw_article_created": false
}
```

Codebase locations:

- URL normalization: `app/crawler/url_normalizer.py`
- Duplicate check: `app/services/crawler_pipeline_service.py`
- Repository lookup: `app/repositories/article_repository.py`

The `articles_raw.url_hash` field is globally unique, so a normalized URL can only be stored once.

## Step 5: Extract The Article Page

The crawler downloads the article page and extracts:

- Article title.
- Readable paragraph text.
- Website-provided categories.
- Website-provided tags.
- Unchanged raw HTML.
- Source image candidates.

Example HTML input:

```html
<meta property="article:section" content="Immigration">
<meta property="article:tag" content="residence permit">
<meta property="og:image" content="/images/residence.jpg">

<article>
  <h1>New residence rules take effect</h1>
  <p>The Slovak government introduced new residence requirements...</p>
</article>
```

Example extracted result:

```json
{
  "title": "New residence rules take effect",
  "source_categories": ["Immigration"],
  "source_tags": ["residence permit"],
  "image_candidates": [
    {
      "original_url": "/images/residence.jpg",
      "resolved_url": "https://example.sk/images/residence.jpg",
      "priority": 0
    }
  ]
}
```

The extracted article text receives a deterministic metadata header:

```text
Source categories: Immigration
Source tags: residence permit

Original content:
The Slovak government introduced new residence requirements...
```

This enriched text is later sent to OpenAI for classification and rewriting.

Image discovery preference:

1. Open Graph and Twitter images.
2. JSON-LD images.
3. Images inside `<article>` or `<main>`.

Codebase locations:

- Page extraction: `app/crawler/extractor.py`
- Metadata extraction: `ArticleExtractor._extract_source_metadata`
- Metadata header: `ArticleExtractor.prepend_source_metadata`
- Image discovery: `ArticleExtractor._extract_image_candidates`

## Step 6: Save The Raw Article

The extracted information is saved into `articles_raw`.

Example stored row:

```json
{
  "id": "raw-article-1",
  "source_id": "source-1",
  "original_url": "https://example.sk/residence-rules",
  "title_original": "New residence rules take effect",
  "text_original": "Source categories: Immigration\nSource tags: residence permit\n\nOriginal content:\n...",
  "source_categories": ["Immigration"],
  "source_tags": ["residence permit"],
  "language": "sk",
  "crawl_run_id": "crawl-run-1"
}
```

The source page HTML is stored separately in `raw_html`.

Codebase locations:

- Raw article creation: `CrawlerPipelineService._create_raw_article`
- Raw article model: `app/models/article.py`
- Raw article repository: `app/repositories/article_repository.py`

## Step 7: Download And Verify Source Images

Every discovered image candidate is downloaded and validated.

An image is accepted only if:

- It downloads successfully.
- It decodes as JPEG, PNG, WebP, or GIF.
- It is at least `120 x 120`.
- It is below the configured size limit.
- Its content is not already stored for that raw article.

Example candidate input:

```json
{
  "resolved_url": "https://example.sk/images/residence.jpg",
  "alt_text": "Foreign police office",
  "priority": 0
}
```

Example stored `article_raw_images` row:

```json
{
  "id": "image-1",
  "raw_article_id": "raw-article-1",
  "local_path": "sources/source-1/image-1.jpg",
  "public_url": "/media/sources/source-1/image-1.jpg",
  "mime_type": "image/jpeg",
  "width": 1600,
  "height": 900,
  "is_cover": true
}
```

The first valid downloaded image becomes the raw article's cover image.

Codebase locations:

- Image validation and persistence: `app/services/source_image_service.py`
- Image model: `ArticleRawImage` in `app/models/article.py`
- Media settings: `app/config/settings.py`
- Public `/media` mount: `app/main.py`
- Shared Docker media volume: `docker-compose.yml`

## Step 8: Classify All Newly Created Raw Articles

After all due sources are crawled, every newly created raw article from the current crawl cycle is sent to OpenAI in one classification batch.

Example OpenAI input:

```text
ID: raw-article-1
Title: New residence rules take effect
Text excerpt:
Source categories: Immigration
Source tags: residence permit

Original content:
The Slovak government introduced...

---

ID: raw-article-2
Title: Foreign police changes appointment process
Text excerpt:
Source categories: Slovakia
Source tags: foreigners, appointments

Original content:
The foreign police announced...
```

Example classification result:

```json
{
  "items": [
    {
      "raw_article_id": "raw-article-1",
      "is_rejected": false,
      "categories": ["residency", "legal"],
      "tags": ["residence permit", "foreigners"],
      "priority": "high",
      "flags": [],
      "relevance_hits": 4,
      "impact_hits": 3
    },
    {
      "raw_article_id": "raw-article-2",
      "is_rejected": false,
      "categories": ["residency"],
      "tags": ["foreign police"],
      "priority": "medium",
      "flags": [],
      "relevance_hits": 3,
      "impact_hits": 2
    }
  ]
}
```

The source-provided categories and tags help OpenAI classify articles, but the final grouping uses the categories returned by OpenAI.

Codebase locations:

- Classification input creation: `CrawlerPipelineService._process_raw_article`
- OpenAI classifier: `app/crawler/classifier.py`
- Active editorial categories: `categories` PostgreSQL table through `app/repositories/category_repository.py`

## Step 9: Reject Or Score Each Article

OpenAI can reject irrelevant, clickbait, gossip, or otherwise unsuitable articles.

Each accepted article receives this score:

```text
overall =
    source quality
  + freshness
  + relevance
  + impact
```

Example score input:

```json
{
  "source_trust_score": 8,
  "published_at": "recent",
  "relevance_hits": 4,
  "impact_hits": 3
}
```

Example score result:

```json
{
  "source_quality": 8,
  "freshness": 10,
  "relevance": 8,
  "impact": 9,
  "overall": 35
}
```

Articles with an overall score below `20` are rejected.

Rejected articles remain in `articles_raw`, but they are not linked to a processed draft.

Codebase locations:

- Scoring formula: `app/crawler/scorer.py`
- Rejection and score threshold: `CrawlerPipelineService._process_raw_article`

## Step 10: Group Accepted Articles By Category

Every accepted article is added to each category returned by OpenAI.

Example classifications:

```json
{
  "raw-article-1": ["residency", "legal"],
  "raw-article-2": ["residency"]
}
```

Resulting groups:

```json
{
  "residency": [
    "raw-article-1",
    "raw-article-2"
  ],
  "legal": [
    "raw-article-1"
  ]
}
```

```mermaid
flowchart TD
    A["Raw article 1"] --> R["residency group"]
    A --> L["legal group"]
    B["Raw article 2"] --> R
    R --> RP["One residency processed draft"]
    L --> LP["One legal processed draft"]
```

This creates:

- One `residency` processed draft using raw articles 1 and 2.
- One `legal` processed draft using raw article 1.

A single raw article can therefore contribute to multiple processed articles.

Grouping happens only across raw articles newly created during the current crawl cycle. Existing raw articles from earlier crawl cycles are not included.

Codebase location:

- Category grouping: `CrawlerPipelineService._process_raw_article`

## Step 11: Combine Each Category Group With OpenAI

For each category group, the system sends all associated raw articles to the rewrite model.

Example rewrite input:

```text
Working title: residency catch-up
Category: residency
Priority: high

Source 1
URL: https://example.sk/residence-rules
Title: New residence rules take effect
Text excerpt: ...

---

Source 2
URL: https://other.sk/foreign-police-appointments
Title: Foreign police changes appointment process
Text excerpt: ...
```

OpenAI is instructed to:

- Produce one Vietnamese category catch-up article.
- Merge overlapping source stories into the same section.
- Keep unrelated topics in separate sections.
- Cite the relevant source URLs.
- Return title, summary, content, tags, and SEO metadata.

Example OpenAI result:

```json
{
  "title": "Nhung thay doi moi ve cu tru tai Slovakia",
  "summary": "Slovakia vua cong bo mot so thay doi...",
  "content": "## Quy dinh cu tru moi\n...\n\n## Dat lich voi canh sat ngoai kieu\n...",
  "tags": ["cu tru", "canh sat ngoai kieu", "Slovakia"],
  "seo_title": "Thay doi moi ve cu tru tai Slovakia",
  "seo_description": "Thong tin moi ve giay phep cu tru va lich hen."
}
```

The actual OpenAI response is expected to contain Vietnamese Unicode text. The example above uses ASCII for repository documentation consistency.

Codebase locations:

- Grouped rewrite creation: `CrawlerPipelineService._create_grouped_draft`
- OpenAI rewrite service: `app/crawler/rewriter.py`
- Rewrite prompt: `ArticleRewriter._build_prompt`
- Source citation enforcement: `ArticleRewriter._ensure_source_citations`

## Step 12: Save The Processed Draft

The OpenAI result is saved into `articles_processed`.

Example processed row:

```json
{
  "title": "Nhung thay doi moi ve cu tru tai Slovakia",
  "summary": "Slovakia vua cong bo mot so thay doi...",
  "content": "## Quy dinh cu tru moi...",
  "categories": ["residency"],
  "tags": ["cu tru", "canh sat ngoai kieu", "Slovakia"],
  "priority": "high",
  "status": "draft",
  "needs_human_review": true,
  "flags": ["needs_review"],
  "source_images": [
    {
      "id": "image-1",
      "raw_article_id": "raw-article-1",
      "public_url": "/media/sources/source-1/image-1.jpg",
      "is_cover": true
    },
    {
      "id": "image-2",
      "raw_article_id": "raw-article-2",
      "public_url": "/media/sources/source-2/image-2.jpg",
      "is_cover": false
    }
  ]
}
```

All verified images from contributing raw articles are copied into the processed article's `source_images` JSON snapshot. If the group has no valid source images, OpenAI returns one image prompt and Gemini generates one validated local cover image instead.

The first image from the first raw article becomes the default processed cover image.

Codebase locations:

- Processed article creation: `CrawlerPipelineService._create_grouped_draft`
- Image snapshot creation: `CrawlerPipelineService._source_image_snapshot`
- Processed article model: `ArticleProcessed` in `app/models/article.py`

## Step 13: Link The Processed Draft To Raw Sources

The processed article is linked to its contributing raw articles through `article_processed_sources`.

Example links:

```json
[
  {
    "processed_article_id": "processed-1",
    "raw_article_id": "raw-article-1",
    "source_role": "primary"
  },
  {
    "processed_article_id": "processed-1",
    "raw_article_id": "raw-article-2",
    "source_role": "supporting"
  }
]
```

The first raw article in the category group is marked as `primary`. Remaining raw articles are marked as `supporting`.

Currently, the primary article is selected by input order. It is not selected by highest score or newest publication date.

Codebase locations:

- Source linking: `CrawlerPipelineService._create_grouped_draft`
- Join-table model: `ArticleProcessedSource` in `app/models/article.py`
- Repository linking method: `ArticleProcessedRepository.link_raw`

## Step 14: Send The Draft To Review Queue

Every generated processed article starts with:

```json
{
  "status": "draft",
  "needs_human_review": true
}
```

The processed article appears in the admin Review Queue. An admin can:

- Edit its content and metadata.
- Select a different source image as the cover.
- Approve it.
- Reject it.
- Publish it.

Only processed articles with `approved` or `published` status are available through public article APIs.

## Database Data Flow

```mermaid
erDiagram
    SOURCES ||--o{ ARTICLES_RAW : discovers
    CRAWL_RUNS ||--o{ ARTICLES_RAW : contains
    ARTICLES_RAW ||--o{ ARTICLE_RAW_IMAGES : has
    ARTICLES_PROCESSED ||--o{ ARTICLE_PROCESSED_SOURCES : has
    ARTICLES_RAW ||--o{ ARTICLE_PROCESSED_SOURCES : contributes_to
    ARTICLES_PROCESSED ||--o{ ARTICLE_GENERATED_IMAGES : has

    SOURCES {
        uuid id
        text url
        string source_type
        string crawl_frequency
        int trust_score
    }

    ARTICLES_RAW {
        uuid id
        uuid source_id
        text original_url
        string url_hash
        text text_original
        json source_categories
        json source_tags
    }

    ARTICLE_RAW_IMAGES {
        uuid id
        uuid raw_article_id
        text local_path
        text public_url
        string content_hash
        bool is_cover
    }

    ARTICLES_PROCESSED {
        uuid id
        text title
        text content
        json source_images
        json categories
        string status
    }

    ARTICLE_GENERATED_IMAGES {
        uuid id
        uuid processed_article_id
        text prompt
        string model
        text local_path
        int prompt_tokens
        int completion_tokens
    }

    ARTICLE_PROCESSED_SOURCES {
        uuid processed_article_id
        uuid raw_article_id
        string source_role
    }
```

## Metadata Backfill Workflow

The scheduled metadata backfill runs every ten minutes for older raw articles that do not have `metadata_extracted_at`.

```mermaid
flowchart LR
    A["Find old raw articles missing metadata"] --> B["Refetch original page"]
    B --> C["Extract categories, tags, and images"]
    C --> D["Update articles_raw"]
    D --> E["Store valid article_raw_images"]
    E --> F["Refresh linked processed source_images snapshots"]
```

The backfill:

- Updates existing raw metadata and images.
- Refreshes source image snapshots in linked processed articles.
- Does not rerun OpenAI classification.
- Does not rewrite processed article content.

Codebase locations:

- Backfill schedule: `app/workers/celery_app.py`
- Backfill task: `app/workers/tasks.py`
- Backfill service: `app/services/source_metadata_backfill_service.py`

## Important Current Behaviors And Limitations

1. Only RSS crawling is fully implemented. Sitemap and listing-page crawling are scaffolded but return no candidates.

2. Combining is category-based, not story-based. Two unrelated `health` articles can be placed in the same processed health catch-up.

3. A raw article assigned multiple categories contributes to multiple processed drafts.

4. Only newly discovered articles from the current crawl cycle are classified and combined. Existing raw articles are not reconsidered.

5. The first raw article becomes the primary source based on input order. It is not necessarily the newest or strongest source.

6. The source model's `default_category` field is currently not used during classification or grouping.

7. Website-provided categories and tags help OpenAI classification because they are prepended to `text_original`. They do not directly determine the processed article category.

8. Source images are downloaded before classification. Images from rejected raw articles remain stored with their raw article but are not copied into a processed draft. Gemini is called only when an accepted category group has no source image.

9. OpenAI classification and rewriting are required. Gemini is additionally required for image-less groups. If required generation fails, that category draft is not created.

10. The metadata backfill enriches old records and refreshes images but does not reclassify or rewrite them.
