from datetime import datetime, timezone


def utc_now() -> datetime:
    """Return the current time as a timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def utc_now_naive() -> datetime:
    """Return naive UTC for SQLAlchemy DateTime columns and timestamp strings.

    The models and the PostgreSQL migration use ``TIMESTAMP WITHOUT TIME
    ZONE``; existing API serializers also expect the naive UTC values produced
    by the deprecated ``datetime.utcnow()``. Strip tzinfo only at those
    persistence/serialization boundaries.
    """
    return utc_now().replace(tzinfo=None)
