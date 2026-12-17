from datetime import datetime, timezone


def utc_now() -> datetime:
    """Return the current time as a timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def utc_now_naive() -> datetime:
    """Return naive UTC for legacy SQLAlchemy DateTime columns and wire strings.

    PostgreSQL migrations currently declare ``TIMESTAMP WITHOUT TIME ZONE``
    and existing Android/Web JSON contracts parse naive ISO UTC strings without
    explicit ``+00:00`` offsets; tzinfo is stripped only at persistence and
    serialization boundaries.
    """
    return utc_now().replace(tzinfo=None)


def ensure_utc_aware(dt: datetime) -> datetime:
    """Normalize a naive or offset-aware datetime to timezone-aware UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)
