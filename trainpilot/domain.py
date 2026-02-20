from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass(frozen=True)
class TimeWindow:
    start: datetime
    end: datetime

    @property
    def duration_minutes(self) -> int:
        return int((self.end - self.start).total_seconds() // 60)


@dataclass(frozen=True)
class BusyBlock:
    start: datetime
    end: datetime


@dataclass(frozen=True)
class WeatherBlock:
    start: datetime
    end: datetime
    precip_prob: Optional[float]
    wind_speed_mph: Optional[float]
    short_forecast: str


@dataclass(frozen=True)
class TrainingFeatures:
    days_since_last_activity: Optional[int]
    total_duration_7d: int
    total_distance_7d: float
    hard_days_3d: int
    long_run_7d: int


@dataclass(frozen=True)
class Recommendation:
    session_type: str
    duration_min: int
    primary_window: Optional[TimeWindow]
    secondary_window: Optional[TimeWindow]
    weather_note: str
    reasoning: list[str]
    features_json: dict
    decision_trace_json: list[str]
    confidence: float
