# Tài Liệu High-level Dự Án AI Newsroom Crawler

## 1. Tầm Nhìn Sản Phẩm

AI Newsroom Crawler là hệ thống crawl, lọc, xử lý và viết lại tin tức cho NguoiViet.sk.

Mục tiêu sản phẩm là tạo ra:

> Bản tin Slovakia dễ hiểu cho người Việt.

Đối tượng chính là người Việt đang sống, học tập, làm việc, kinh doanh hoặc có gia đình tại Slovakia. Nội dung cần ngắn gọn, dễ hiểu, thực tế, hữu ích và tránh giật tít.

Hệ thống không nhằm thay thế báo chí gốc. Hệ thống chỉ chọn lọc các thông tin có ích, viết lại bằng tiếng Việt theo cách dễ hiểu hơn, và luôn giữ link nguồn để người đọc có thể kiểm tra thêm.

## 2. Nguyên Tắc Thiết Kế

Các nguyên tắc quan trọng của v1:

- Ưu tiên chất lượng hơn số lượng.
- Chỉ chọn tin có ảnh hưởng hoặc có giá trị thực tế với người Việt ở Slovakia.
- Không copy nguyên bài báo Slovakia.
- Không đăng drama, tin lá cải, tin giật gân, clickbait hoặc tin đồn.
- Nội dung gốc chỉ được lưu nội bộ để kiểm tra, debug và audit.
- Nội dung công khai phải là bản viết lại ngắn bằng tiếng Việt.
- V1 luôn cần người duyệt trước khi public.
- Hệ thống phải đơn giản trước: RSS là luồng crawl chính; sitemap và listing page là phần mở rộng tiếp theo.
- Public API không được trả về `raw_html` hoặc `text_original`.
- Các quyết định quan trọng của AI phải có thể kiểm tra lại qua score, flags và nguồn bài gốc.

## 3. Logic Nghiệp Vụ Tổng Quan

Hệ thống hoạt động theo pipeline:

```text
sources
-> crawl bài gốc
-> articles_raw
-> lọc và chấm điểm
-> AI viết lại
-> articles_processed
-> editor review
-> approved/published
-> public API/feed
```

Lịch crawl mặc định:

- Crawl chính lúc 09:00 hằng ngày.
- Crawl chính lúc 21:00 hằng ngày.
- Mỗi source vẫn có lịch riêng để quyết định có nên crawl trong cycle đó hay không.

Các bảng nghiệp vụ chính:

- `sources`: lưu URL nguồn crawl như RSS, sitemap hoặc listing page.
- `articles_raw`: lưu URL bài gốc và nội dung đã extract, chỉ dùng nội bộ.
- `articles_processed`: lưu bài viết đã được AI viết lại.
- `article_processed_sources`: liên kết một bài viết đã xử lý với một hoặc nhiều bài raw.
- `crawl_runs`: lưu thông tin từng lần crawl.
- `categories`, `keywords`: lưu taxonomy và keyword để phân loại.
- `users`: lưu tài khoản admin/editor/viewer.
- `audit_logs`, `llm_usage_logs`, `budget_ledger`: phục vụ kiểm tra, audit và kiểm soát chi phí.

Workflow editorial:

1. Crawler lấy bài mới từ các source đang active.
2. Hệ thống normalize URL và dedup bằng URL hash.
3. Bài gốc được lưu vào `articles_raw`.
4. Rules engine lọc blacklist, phân loại category và tính điểm.
5. Bài phù hợp được AI viết lại thành draft trong `articles_processed`.
6. Draft luôn có `needs_human_review=true`.
7. Editor kiểm tra, sửa, reject, approve hoặc publish.
8. Chỉ bài `approved` hoặc `published` mới xuất hiện ở public API.

## 4. Nguồn Tin Và Cấu Trúc Source

V1 hỗ trợ các loại source:

- `rss`
- `sitemap`
- `listing_page`

Các nhóm source dự kiến:

- TASR / Teraz RSS
- SME.sk
- Aktuality.sk
- STVR
- Website bộ/ngành Slovakia
- Slov-lex
- Profesia.sk

Một source lưu các thông tin cấp cao:

```text
id
name
url
source_type
default_category
language
crawl_frequency
crawl_weekday
trust_score
active
created_at
last_crawled_at
```

Ý nghĩa quan trọng:

- `url`: URL nguồn crawl, ví dụ RSS feed hoặc listing page.
- `source_type`: cách crawler đọc source.
- `default_category`: category gợi ý, không phải category cuối cùng của bài.
- `language`: ngôn ngữ chính của source, ví dụ `sk`, `en`, `vi`.
- `crawl_frequency`: `daily`, `weekly`, hoặc `monthly_first_weekday`.
- `crawl_weekday`: dùng cho weekly và monthly first weekday.
- `trust_score`: độ tin cậy của source, từ 0 đến 10.
- `last_crawled_at`: thời điểm source được crawl gần nhất.

Quy tắc lịch crawl:

- `daily`: có thể crawl mỗi ngày.
- `weekly + monday`: chỉ crawl vào thứ Hai nếu chưa crawl trong ngày đó.
- `monthly_first_weekday + monday`: chỉ crawl vào thứ Hai đầu tiên của tháng.

## 5. Lưu Bài Gốc Và Dedup

Bài gốc được lưu trong `articles_raw`.

Các field quan trọng:

```text
id
source_id
original_url
url_hash
title_original
text_original
raw_html
language
published_at
fetched_at
crawl_run_id
```

Trước khi lưu, URL bài viết phải được normalize:

- Xóa tracking params như `utm_*`.
- Xóa `fbclid`, `gclid` và các tracking params tương tự.
- Xóa fragment như `#comments`.
- Normalize trailing slash.
- Resolve redirect nếu có thể.

Sau khi normalize:

```text
url_hash = sha256(original_url)
```

V1 chỉ dedup bằng `url_hash`.

Nếu `url_hash` đã tồn tại:

- Không tạo thêm row mới trong `articles_raw`.
- Không xử lý lại bài đó.
- Có thể ghi nhận vào crawl stats là duplicate.

V1 không dùng:

- `content_hash`
- semantic deduplication
- title similarity
- embeddings
- pgvector

Nếu nhiều bài raw khác nhau cùng nói về một chủ đề, việc kết hợp chúng thành một bài viết chung sẽ được thực hiện ở tầng `articles_processed` thông qua bảng `article_processed_sources`, không phải bằng content dedup.

## 6. Phân Loại Bài Viết

V1 dùng rules-first classification, dựa trên keyword tiếng Slovak và tiếng Anh.

Các category chính:

| Slug | Tên tiếng Việt | Nhóm điều hướng |
|---|---|---|
| `community-news` | Tin tức cộng đồng | Cộng đồng người Việt |
| `education` | Giáo dục | Gia đình & Đời sống |
| `culture` | Văn hóa | Cộng đồng người Việt |
| `sports` | Thể thao | Gia đình & Đời sống |
| `travel` | Du lịch | Gia đình & Đời sống |
| `health` | Sức khỏe | Gia đình & Đời sống |
| `legal` | Tư vấn pháp lý | Người Việt cần biết |
| `visa` | Visa | Người Việt cần biết |
| `residency` | Định cư | Người Việt cần biết |
| `tax` | Thuế | Người Việt cần biết |
| `insurance` | Bảo hiểm | Người Việt cần biết |
| `business` | Hợp tác - đầu tư | Việc làm & Kinh doanh |
| `jobs` | Việc làm | Việc làm & Kinh doanh |

Các feed động:

- `Slovakia hôm nay`: không phải category thật.
- `Tin nhanh Slovakia`: không phải category thật.

`Slovakia hôm nay` lấy các bài mới, điểm cao, có liên quan trong vòng 24-48 giờ.

`Tin nhanh Slovakia` lấy các bài `high` hoặc `hot_news`, dùng cho ticker/header.

## 7. Blacklist Và Quy Tắc Không Đăng

Không xử lý hoặc không đăng các bài có nội dung:

- Tin lá cải.
- Horoscope/tử vi.
- Drama tình cảm.
- Clickbait.
- Tin đồn.
- Tin giật gân.
- Nội dung cực đoan chính trị.
- Nội dung thao túng cảm xúc.
- Nội dung không có giá trị thực tế với người Việt ở Slovakia.

Keyword blacklist ví dụ:

```text
celebrity gossip
horoscope
relationship drama
clickbait
rumor
sensational
bulvár
horoskop
dráma vzťahov
klebety
senzácia
```

## 8. Thuật Toán Scoring

Mỗi bài được chấm theo công thức:

```text
overall = source_quality + freshness + relevance + impact
```

Mỗi thành phần có thang điểm từ 0 đến 10.

### 8.1 `source_quality`

Độ tin cậy của nguồn tin.

Nguồn chính thức hoặc nguồn báo chí uy tín có điểm cao hơn.

Ví dụ:

- Website chính phủ hoặc Slov-lex: 9-10.
- Hãng tin/báo lớn: 7-9.
- Source tổng hợp hoặc ít quan trọng hơn: 4-7.

### 8.2 `freshness`

Độ mới của bài viết.

Quy tắc:

- Bài rất mới, dưới khoảng 6 giờ: gần 10 điểm.
- Điểm giảm dần theo thời gian.
- Sau khoảng 72 giờ: gần 0 điểm.

Mục tiêu là ưu tiên tin mới cho các feed như `Slovakia hôm nay` và `Tin nhanh Slovakia`.

### 8.3 `relevance`

Mức độ liên quan tới người Việt ở Slovakia.

Điểm cao khi bài viết liên quan tới:

- Cư trú.
- Visa.
- Luật.
- Thuế.
- Bảo hiểm.
- Trường học.
- Y tế.
- Việc làm.
- Cộng đồng người Việt.
- Chi phí sinh hoạt.
- Giao thông và cảnh báo thực tế.

### 8.4 `impact`

Mức độ ảnh hưởng thực tế.

Impact cao khi bài viết có thể ảnh hưởng trực tiếp tới:

- Giấy tờ cư trú.
- Visa.
- Thuế.
- Luật mới.
- Lạm phát.
- Học sinh/trường học.
- Cảnh báo y tế.
- Thời tiết nguy hiểm.
- Giao thông.
- Giá điện, năng lượng, xăng dầu.
- Tình huống khẩn cấp trong cộng đồng.

High-priority keyword ví dụ:

```text
foreigners
residence permit
visa
tax
law
inflation
school
health warning
migration
weather warning
transport disruption
energy
traffic
community emergency
cudzinci
povolenie na pobyt
víza
daň
zákon
inflácia
škola
zdravotné varovanie
migrácia
výstraha počasia
doprava
energie
```

### 8.5 Quy Tắc Theo Điểm

```text
overall < 20:
  bỏ qua hoặc reject

20 <= overall < 30:
  tạo draft, cần editor review

overall >= 30:
  tạo draft quan trọng, cần editor review
```

V1 không auto-publish dù điểm cao. Người duyệt vẫn là bước bắt buộc.

## 9. Priority

Priority mô tả mức độ quan trọng editorial của bài.

Các mức:

- `low`
- `medium`
- `high`
- `hot_news`

Ý nghĩa:

- `low`: có thể hữu ích nhưng không cấp bách.
- `medium`: phù hợp để review và đăng nếu nội dung đủ rõ.
- `high`: có ảnh hưởng rõ tới người Việt ở Slovakia.
- `hot_news`: tin gấp, ảnh hưởng rộng, cần ưu tiên review.

`needs_human_review` là field riêng, không trộn vào `priority`.

Một bài có thể là `hot_news` nhưng vẫn cần human review trước khi public.

## 10. Quy Tắc AI Viết Lại

OpenAI là provider chính cho rewrite.

Output mặc định là tiếng Việt.

Yêu cầu với bài viết:

- Title trung tính, không giật tít.
- Summary gồm 3-6 câu dễ hiểu.
- Content thường dài 150-300 từ.
- Tối đa 400 từ.
- Có link nguồn.
- Giữ đúng facts.
- Không bịa số liệu.
- Không bịa tên người.
- Không bịa ngày tháng.
- Không bịa trích dẫn.
- Không bịa chi tiết pháp lý.

Với bài `high` hoặc `hot_news`, thêm mục:

```text
Tại sao điều này quan trọng với bạn?
```

Mục này giải thích ngắn gọn vì sao thông tin ảnh hưởng tới người Việt ở Slovakia.

Nếu chưa cấu hình `OPENAI_API_KEY`, hệ thống không tạo draft rewrite và ghi nhận candidate là lỗi xử lý để tránh đưa nội dung fallback vào review queue.

## 11. Quy Tắc Hình Ảnh

Mỗi bài `approved` hoặc `published` nên có cover image metadata.

Trong v1:

- Hệ thống dùng Gemini image generation khi `GEMINI_API_KEY` và S3-compatible storage được cấu hình.
- Lỗi tạo ảnh không được làm hỏng pipeline review.
- Nếu không tạo được ảnh, bài vẫn có thể vào review queue với flag `image_generation_failed`.

Cấu trúc metadata hình ảnh:

```json
{
  "model": "gemini-2.5",
  "images": [
    {
      "img_location": "cover",
      "img_url": "https://...",
      "prompt": "prompt used to generate this image"
    }
  ]
}
```

## 12. Public Feed Và API

Public API chỉ trả về bài đã `approved` hoặc `published`.

Các endpoint chính:

```text
GET /api/v1/articles
GET /api/v1/articles/{slug}
GET /api/v1/feeds/slovakia-hom-nay
GET /api/v1/feeds/ticker
GET /api/v1/categories
```

Quy tắc `Slovakia hôm nay`:

- Tối đa 10 bài.
- Chỉ lấy bài mới trong khoảng 24-48 giờ.
- Ưu tiên điểm cao và độ mới.
- Lấy từ nhiều category khác nhau.
- Không phải category thật.

Quy tắc `Tin nhanh Slovakia`:

- 4-8 bài.
- Chỉ lấy bài `high` hoặc `hot_news`.
- Dùng cho ticker/header.
- Không phải category thật.

Public API không được trả về:

- `raw_html`
- `text_original`
- nội dung gốc đầy đủ từ nguồn báo.

## 13. Admin Workflow

Admin UI phục vụ vận hành newsroom.

Các khu vực chính:

- Dashboard.
- Review queue.
- Article editor.
- Source management.
- Keyword/category management.
- User management.
- Audit log.
- Budget/LLM usage log.

Role:

- `admin`: toàn quyền.
- `editor`: review, edit, approve, reject, publish.
- `viewer`: chỉ xem.

Editor có thể:

- Xem danh sách draft.
- Sửa title, summary, content.
- Sửa categories và tags.
- Kiểm tra score và flags.
- Approve bài.
- Reject bài.
- Publish bài.

## 14. Bảo Mật Và Copyright

Nguyên tắc bảo mật:

- Không log API key.
- Không log password hoặc token.
- Không public raw source content.
- Admin endpoint phải có auth.
- Password phải được hash bằng bcrypt.

Nguyên tắc copyright:

- Không copy nguyên bài báo Slovakia.
- Không publish full raw text.
- Luôn có link nguồn.
- Nội dung public là bản viết lại ngắn bằng tiếng Việt.
- Raw HTML chỉ dùng cho audit/debug nội bộ.

## 15. Phạm Vi V1

V1 bao gồm:

- FastAPI backend.
- Tortoise ORM.
- Aerich migration setup.
- PostgreSQL.
- Redis.
- Celery worker.
- Celery Beat.
- RSS crawler.
- URL normalization.
- URL-hash dedup.
- Rules-first classification.
- Scoring algorithm.
- OpenAI rewrite với fallback draft.
- Processed article review workflow.
- Public API.
- Admin API/UI cơ bản.
- Seed source/category scripts.

V1 chưa bao gồm:

- Auto-post Facebook.
- Auto-publish không cần người duyệt.
- Reader-facing frontend.
- Semantic deduplication.
- `pgvector`.
- Embeddings classification.
- Content-hash dedup.
- Production hosting.
- Crawl đầy đủ sitemap/listing page cho mọi source.
- Điều tra/phóng sự gốc.

## 16. Tiêu Chí Thành Công

Một bản v1 được xem là đạt khi:

- Hệ thống có thể chạy crawl cycle theo lịch.
- Source active được kiểm tra theo frequency riêng.
- URL trùng không tạo duplicate raw article.
- Raw content không bị lộ qua public API.
- AI tạo được draft tiếng Việt hoặc fallback draft.
- Draft luôn cần người duyệt.
- Editor có thể approve/reject/publish.
- Public API chỉ trả về bài approved/published.
- `Slovakia hôm nay` trả về tối đa 10 bài phù hợp.
- `Tin nhanh Slovakia` trả về các bài high/hot.
- Developer mới đọc tài liệu này có thể hiểu mục tiêu sản phẩm, logic nghiệp vụ và ranh giới v1.

## 17. Những Quyết Định Không Được Đảo Ngược Trong V1

Các quyết định sau là mặc định của v1:

- Dedup chỉ bằng URL hash.
- Review-first, không auto-publish.
- Không dùng SQLAlchemy.
- Không dùng Alembic.
- Không dùng pgvector.
- Không dùng embedding classification.
- Không public raw HTML.
- Không public text gốc đã extract.
- Nội dung công khai phải là bản viết lại ngắn bằng tiếng Việt.
