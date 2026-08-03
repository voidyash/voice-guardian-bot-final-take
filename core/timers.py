from __future__ import annotations

from datetime import datetime, timezone

UTC = timezone.utc


def utcnow() -> datetime:
    return datetime.now(UTC)


def seconds_between(start: datetime, end: datetime | None = None) -> float:
    end = end or utcnow()
    delta = end - start
    return max(0.0, delta.total_seconds())


def elapsed_since(started: datetime | None, now: datetime | None = None) -> float:
    if started is None:
        return 0.0
    return seconds_between(started, now)
