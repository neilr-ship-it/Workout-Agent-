from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo


def parse_iso_datetime(value: str) -> datetime:
    # Provider timestamps often end with Z; fromisoformat expects +00:00.
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def to_local_naive(value: datetime, timezone: str) -> datetime:
    return value.astimezone(ZoneInfo(timezone)).replace(tzinfo=None)
