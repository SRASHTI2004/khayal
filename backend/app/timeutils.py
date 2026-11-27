"""Local wall-clock helpers for the India-first medicine schedule."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

INDIA_TIMEZONE = timezone(timedelta(hours=5, minutes=30), name="IST")


def india_now_naive() -> datetime:
    """Return India local time as a naive datetime for existing SQLite columns."""
    return datetime.now(INDIA_TIMEZONE).replace(tzinfo=None, microsecond=0)
