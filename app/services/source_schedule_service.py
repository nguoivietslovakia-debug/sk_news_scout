"""Source scheduling service."""

from calendar import monthcalendar
from datetime import datetime, timezone

from app.config.constants import CrawlFrequency, Weekday
from app.models.source import Source


WEEKDAY_INDEX = {
    Weekday.MONDAY: 0,
    Weekday.TUESDAY: 1,
    Weekday.WEDNESDAY: 2,
    Weekday.THURSDAY: 3,
    Weekday.FRIDAY: 4,
    Weekday.SATURDAY: 5,
    Weekday.SUNDAY: 6,
}


class SourceScheduleService:
    """Determine whether a source should be crawled."""

    @staticmethod
    def is_due(source: Source, now: datetime | None = None) -> bool:
        """Return whether a source is due for crawling."""
        current_time = now or datetime.now(timezone.utc)
        if source.last_crawled_at is None:
            return True

        last_crawled_at = source.last_crawled_at
        if last_crawled_at.tzinfo is None:
            last_crawled_at = last_crawled_at.replace(tzinfo=timezone.utc)

        if source.crawl_frequency == CrawlFrequency.DAILY:
            return current_time.date() > last_crawled_at.date()

        if source.crawl_weekday is None:
            return False

        configured_weekday = WEEKDAY_INDEX[source.crawl_weekday]
        if source.crawl_frequency == CrawlFrequency.WEEKLY:
            return current_time.weekday() == configured_weekday and current_time.date() > last_crawled_at.date()

        if source.crawl_frequency == CrawlFrequency.MONTHLY_FIRST_WEEKDAY:
            first_weekday_date = SourceScheduleService._first_weekday_date(
                year=current_time.year,
                month=current_time.month,
                weekday=configured_weekday,
            )
            return current_time.date() == first_weekday_date and current_time.date() > last_crawled_at.date()

        return False

    @staticmethod
    def _first_weekday_date(year: int, month: int, weekday: int):
        """Return date for the first configured weekday in a month."""
        for week in monthcalendar(year, month):
            day = week[weekday]
            if day:
                return datetime(year, month, day, tzinfo=timezone.utc).date()
        raise ValueError("Invalid month calendar")


source_schedule_service = SourceScheduleService()
