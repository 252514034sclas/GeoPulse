from datetime import datetime, timezone


def utc_now() -> datetime:
    """Return the current time as a timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def utc_now_naive() -> datetime:
    """Return naive UTC for legacy SQLite columns and timestamp strings.

    SQLAlchemy DateTime columns and the existing API serializers expect the
    same naive UTC values produced by the deprecated ``datetime.utcnow()``.
    Strip tzinfo only at those persistence/serialization boundaries.
    """
    return utc_now().replace(tzinfo=None)
