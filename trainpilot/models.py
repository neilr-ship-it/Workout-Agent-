from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from sqlalchemy import JSON, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from trainpilot.db import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="America/New_York")
    home_lat: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    home_lon: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    settings: Mapped["UserSettings"] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")


class UserSettings(Base):
    __tablename__ = "user_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)

    day_start_local: Mapped[str] = mapped_column(String(5), default="07:00")
    day_end_local: Mapped[str] = mapped_column(String(5), default="21:00")
    buffer_minutes: Mapped[int] = mapped_column(Integer, default=10)
    min_workout_minutes: Mapped[int] = mapped_column(Integer, default=35)

    morning_bias_weight: Mapped[float] = mapped_column(Float, default=0.25)
    precip_threshold: Mapped[float] = mapped_column(Float, default=0.5)
    wind_threshold_mph: Mapped[int] = mapped_column(Integer, default=20)

    preferred_calendars_json: Mapped[list[str]] = mapped_column(JSON, default=list)

    user: Mapped[User] = relationship(back_populates="settings")


class OAuthToken(Base):
    __tablename__ = "oauth_tokens"
    __table_args__ = (UniqueConstraint("user_id", "provider", name="uq_oauth_user_provider"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    access_token: Mapped[str] = mapped_column(Text, nullable=False)
    refresh_token: Mapped[str] = mapped_column(Text, nullable=False)
    expires_at: Mapped[int] = mapped_column(Integer, nullable=False)
    scopes: Mapped[str] = mapped_column(Text, nullable=False)


class StravaActivity(Base):
    __tablename__ = "strava_activities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    activity_id: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    start_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    activity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    duration_sec: Mapped[int] = mapped_column(Integer, nullable=False)
    distance_m: Mapped[float] = mapped_column(Float, nullable=False)
    avg_hr: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    suffer_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    kudos_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    raw_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)


class CalendarBusyBlock(Base):
    __tablename__ = "calendar_busy_blocks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    day: Mapped[date] = mapped_column(Date, nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    source_calendar: Mapped[str] = mapped_column(String(256), nullable=False)


class WeatherPeriod(Base):
    __tablename__ = "weather_periods"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    period_start: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    temp_f: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    precip_prob: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    wind_speed_mph: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    short_forecast: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    raw_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)


class DailyRecommendation(Base):
    __tablename__ = "daily_recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    day: Mapped[date] = mapped_column(Date, nullable=False)

    recommended_session_type: Mapped[str] = mapped_column(String(16), nullable=False)
    recommended_duration_min: Mapped[int] = mapped_column(Integer, nullable=False)

    primary_window_start: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    primary_window_end: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    secondary_window_start: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    secondary_window_end: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    weather_note: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    reasoning_bullets: Mapped[list[str]] = mapped_column(JSON, default=list)

    features_json: Mapped[dict] = mapped_column(JSON, default=dict)
    decision_trace_json: Mapped[list[str]] = mapped_column(JSON, default=list)

    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)


class Feedback(Base):
    __tablename__ = "feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    day: Mapped[date] = mapped_column(Date, nullable=False)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)


class RunLog(Base):
    __tablename__ = "runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    run_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    details_json: Mapped[dict] = mapped_column(JSON, default=dict)
