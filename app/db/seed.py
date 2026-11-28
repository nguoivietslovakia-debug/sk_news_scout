"""Seed the documented taxonomy and initial sources without overwriting edits.

Run inside the app container: python -m app.db.seed
Preview without connecting to the database: python -m app.db.seed --dry-run
Refresh existing category labels: python -m app.db.seed --refresh-category-labels
"""

import argparse
import asyncio
import json


# Taxonomy from section 6 of project_high_level_document.md. The two dynamic
# public feeds are deliberately excluded because they are not categories.
# The classifier receives label_vi, not navigation_group. Keep each label within
# its 120-character model/API limit while spelling out the category's scope.
CATEGORY_ROWS = (
    (
        "community-news",
        "Cộng đồng người Việt: hội đoàn, sự kiện, tương trợ, hội nhập và thông báo thiết thực tại Slovakia",
        "Cộng đồng người Việt",
    ),
    (
        "education",
        "Giáo dục: tuyển sinh, trường học, học phí, học bổng, công nhận bằng cấp và an toàn học đường",
        "Gia đình & Đời sống",
    ),
    (
        "culture",
        "Văn hóa: tiếng Việt, phong tục, lễ hội, nghệ thuật, di sản và giao lưu văn hóa Việt Nam - Slovakia",
        "Cộng đồng người Việt",
    ),
    (
        "sports",
        "Thể thao: hoạt động rèn luyện, giải đấu, câu lạc bộ và thành tích của cộng đồng tại Slovakia",
        "Gia đình & Đời sống",
    ),
    (
        "travel",
        "Du lịch: điểm đến, đi lại, giao thông công cộng, an toàn hành trình và lưu ý khi qua biên giới",
        "Gia đình & Đời sống",
    ),
    (
        "health",
        "Sức khỏe: khám chữa bệnh, dịch vụ y tế, thuốc, phòng dịch và cảnh báo sức khỏe; quyền lợi bảo hiểm ở mục Bảo hiểm",
        "Gia đình & Đời sống",
    ),
    (
        "legal",
        "Pháp lý: luật mới, quyền và nghĩa vụ, thủ tục hành chính, hợp đồng, nhà ở và bảo vệ người tiêu dùng",
        "Người Việt cần biết",
    ),
    (
        "visa",
        "Visa: thị thực nhập cảnh, Schengen, hồ sơ, lệ phí và lịch hẹn; giấy phép cư trú thuộc mục Định cư",
        "Người Việt cần biết",
    ),
    (
        "residency",
        "Định cư: giấy phép cư trú, gia hạn, thường trú, đoàn tụ gia đình, quốc tịch và thủ tục ngoại kiều",
        "Người Việt cần biết",
    ),
    (
        "tax",
        "Thuế: khai nộp thuế, hạn quyết toán, thuế thu nhập, VAT, khấu trừ, hoàn thuế và nghĩa vụ với cơ quan thuế",
        "Người Việt cần biết",
    ),
    (
        "insurance",
        "Bảo hiểm: y tế, xã hội, thất nghiệp, hưu trí; mức đóng, điều kiện hưởng, trợ cấp và thủ tục yêu cầu quyền lợi",
        "Người Việt cần biết",
    ),
    (
        "business",
        "Kinh doanh: mở và vận hành doanh nghiệp, giấy phép, đầu tư, hợp tác, thị trường và chi phí kinh doanh",
        "Việc làm & Kinh doanh",
    ),
    (
        "jobs",
        "Việc làm: tuyển dụng, giấy phép lao động, hợp đồng, lương tối thiểu, điều kiện làm việc và quyền người lao động",
        "Việc làm & Kinh doanh",
    ),
)

# Publisher RSS directories:
# https://www.teraz.sk/rss
# https://www.aktuality.sk/rss/zoznam/
# General feeds have no category hint; classification uses the active taxonomy.
# Scores are initial editorial defaults and can be changed in the admin UI.
# name, URL, category hint, trust score, source type, active
SOURCE_ROWS = (
    ("TASR / Teraz - Slovensko", "https://www.teraz.sk/rss/slovensko.rss", "", 9, "rss", True),
    ("TASR / Teraz - Regiony", "https://www.teraz.sk/rss/regiony.rss", "", 9, "rss", True),
    ("TASR / Teraz - Ekonomika", "https://www.teraz.sk/rss/ekonomika.rss", "business", 9, "rss", True),
    ("TASR / Teraz - Kultura", "https://www.teraz.sk/rss/kultura.rss", "culture", 9, "rss", True),
    ("TASR / Teraz - Sport", "https://www.teraz.sk/rss/sport.rss", "sports", 9, "rss", True),
    ("TASR / Teraz - Zdravie", "https://www.teraz.sk/rss/zdravie.rss", "health", 9, "rss", True),
    ("SME - Titulka", "https://www.sme.sk/rss-title", "", 8, "rss", True),
    ("Aktuality - Domace", "https://www.aktuality.sk/rss/domace/", "", 8, "rss", True),
    ("Aktuality - Ekonomika", "https://www.aktuality.sk/rss/ekonomika/", "business", 8, "rss", True),
    ("STVR - Spravy", "https://spravy.stvr.sk/feed/", "", 9, "rss", True),
    # Listing-page crawling is not implemented. Keep these planned sources off.
    ("Ministerstvo vnutra SR - Tlacove spravy", "https://www.minv.sk/?tlacove-spravy", "residency", 10, "listing_page", False),
    ("Slov-Lex - Pravne predpisy", "https://www.slov-lex.sk/", "legal", 10, "listing_page", False),
    ("Profesia - Pracovne ponuky", "https://www.profesia.sk/praca/", "jobs", 8, "listing_page", False),
)


def seed_data() -> tuple[list[dict], list[dict]]:
    """Build records using the existing model fields."""
    categories = [
        {"slug": slug, "label_vi": label, "navigation_group": group, "active": True}
        for slug, label, group in CATEGORY_ROWS
    ]
    sources = [
        {
            "name": name,
            "url": url,
            "default_category": category,
            "trust_score": score,
            "source_type": source_type,
            "language": "sk",
            "crawl_frequency": "daily",
            "crawl_weekday": None,
            "active": active,
        }
        for name, url, category, score, source_type, active in SOURCE_ROWS
    ]
    return categories, sources


async def seed_records(refresh_category_labels: bool = False) -> dict[str, int]:
    """Insert missing records atomically, optionally refreshing category labels.

    Existing records are preserved unless label refresh is explicitly requested.
    Refresh changes only label_vi and its modification timestamp.

    The caller must initialize Tortoise first. A PostgreSQL advisory lock keeps
    concurrent seed commands from inserting duplicate source URLs, which do not
    have a database uniqueness constraint.
    """
    from tortoise.transactions import in_transaction

    from app.models.category import Category
    from app.models.source import Source

    categories, sources = seed_data()
    created_categories = updated_categories = created_sources = 0
    async with in_transaction() as connection:
        if connection.capabilities.dialect == "postgres":
            await connection.execute_query("SELECT pg_advisory_xact_lock(73637501)")
        for category in categories:
            slug = category["slug"]
            existing = await Category.filter(slug=slug).first()
            if existing is None:
                await Category.create(**category)
                created_categories += 1
            elif refresh_category_labels and existing.label_vi != category["label_vi"]:
                existing.label_vi = category["label_vi"]
                await existing.save(update_fields=["label_vi", "updated_at"])
                updated_categories += 1
        for source in sources:
            if not await Source.filter(url=source["url"]).exists():
                await Source.create(**source)
                created_sources += 1

    return {
        "categories_created": created_categories,
        "categories_updated": updated_categories,
        "sources_created": created_sources,
        "categories_total": await Category.all().count(),
        "sources_total": await Source.all().count(),
        "sources_active": await Source.filter(active=True).count(),
    }


async def main(refresh_category_labels: bool = False) -> None:
    """Use the same database configuration as the running API."""
    from tortoise import Tortoise

    from app.db.tortoise import TORTOISE_ORM

    try:
        await Tortoise.init(config=TORTOISE_ORM)
        result = await seed_records(refresh_category_labels=refresh_category_labels)
        print(json.dumps(result, indent=2))
    finally:
        await Tortoise.close_connections()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Print seed records without accessing the database.")
    parser.add_argument(
        "--refresh-category-labels",
        action="store_true",
        help="Update existing category labels to the seed wording; preserve other fields and sources.",
    )
    args = parser.parse_args()
    if args.dry_run:
        categories, sources = seed_data()
        print(json.dumps({"categories": categories, "sources": sources}, ensure_ascii=False, indent=2))
    else:
        asyncio.run(main(refresh_category_labels=args.refresh_category_labels))
