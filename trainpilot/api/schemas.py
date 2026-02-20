from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class RecommendationResponse(BaseModel):
    day: str
    recommended_session_type: str
    recommended_duration_min: int
    primary_window_start: datetime | None
    primary_window_end: datetime | None
    secondary_window_start: datetime | None
    secondary_window_end: datetime | None
    weather_note: str | None
    reasoning_bullets: list[str]
    features_json: dict
    decision_trace_json: list[str]
    confidence: float


class RefreshResponse(BaseModel):
    day: str
    strava_new_activities: int
    calendar_busy_blocks: int
    weather_periods: int


class FeedbackRequest(BaseModel):
    rating: Literal[-1, 0, 1]
    note: str = ""
    day: str = Field(default="latest", description="latest|today|YYYY-MM-DD")


class FeedbackResponse(BaseModel):
    day: str
    rating: int
    note: str | None


class SettingsResponse(BaseModel):
    timezone: str
    home_lat: float | None
    home_lon: float | None
    day_start_local: str
    day_end_local: str
    buffer_minutes: int
    min_workout_minutes: int
    morning_bias_weight: float
    precip_threshold: float
    wind_threshold_mph: int
    preferred_calendars_json: list[str]


class SettingsUpdateRequest(BaseModel):
    timezone: str | None = None
    home_lat: float | None = None
    home_lon: float | None = None
    day_start_local: str | None = None
    day_end_local: str | None = None
    buffer_minutes: int | None = None
    min_workout_minutes: int | None = None
    morning_bias_weight: float | None = None
    precip_threshold: float | None = None
    wind_threshold_mph: int | None = None
    preferred_calendars_json: list[str] | None = None


class IntegrationStatusResponse(BaseModel):
    google_connected: bool
    strava_connected: bool
