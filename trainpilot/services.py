from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import desc, select

from trainpilot.bootstrap import ensure_default_user
from trainpilot.calendar_ingestion import fetch_and_store_calendar_busy_blocks
from trainpilot.db import SessionLocal
from trainpilot.features import compute_training_features
from trainpilot.generate import generate_daily_recommendation
from trainpilot.models import DailyRecommendation, Feedback, OAuthToken, User, UserSettings
from trainpilot.strava_ingestion import fetch_and_store_strava_activities
from trainpilot.weather_ingestion import fetch_and_store_weather_periods


def resolve_day(day: str = "today") -> date:
    if day == "today":
        return date.today()
    return datetime.strptime(day, "%Y-%m-%d").date()


def resolve_feedback_day(user_id: int, day: str) -> date:
    if day == "today":
        return date.today()
    if day == "latest":
        with SessionLocal() as session:
            rec = session.scalar(
                select(DailyRecommendation)
                .where(DailyRecommendation.user_id == user_id)
                .order_by(desc(DailyRecommendation.day))
            )
            return rec.day if rec else date.today()
    return resolve_day(day)


def get_user_and_settings(user_id: int) -> tuple[User, UserSettings]:
    with SessionLocal() as session:
        user = session.scalar(select(User).where(User.id == user_id))
        user_settings = session.scalar(select(UserSettings).where(UserSettings.user_id == user_id))
    if user is None or user_settings is None:
        raise RuntimeError("User/settings missing. Run init-db and configure-user first.")
    return user, user_settings


def refresh_all_for_day(user_id: int, day: date) -> dict[str, int]:
    ensure_default_user()
    user, settings = get_user_and_settings(user_id)

    strava_new = fetch_and_store_strava_activities(user_id=user_id, timezone_name=user.timezone, lookback_days=14)
    cal_count = fetch_and_store_calendar_busy_blocks(
        user_id=user_id,
        timezone_name=user.timezone,
        calendar_ids=settings.preferred_calendars_json or ["primary"],
        day=day,
    )
    weather_count = fetch_and_store_weather_periods(
        user_id=user_id,
        day=day,
        lat=user.home_lat or 47.6062,
        lon=user.home_lon or -122.3321,
        timezone_name=user.timezone,
    )
    generate_daily_recommendation(user_id=user_id, day=day)

    return {
        "strava_new_activities": strava_new,
        "calendar_busy_blocks": cal_count,
        "weather_periods": weather_count,
    }


def get_recommendation_for_day(user_id: int, day: date) -> DailyRecommendation | None:
    with SessionLocal() as session:
        return session.scalar(
            select(DailyRecommendation).where(DailyRecommendation.user_id == user_id, DailyRecommendation.day == day)
        )


def get_latest_recommendation(user_id: int) -> DailyRecommendation | None:
    with SessionLocal() as session:
        return session.scalar(
            select(DailyRecommendation)
            .where(DailyRecommendation.user_id == user_id)
            .order_by(desc(DailyRecommendation.day))
        )


def save_feedback(user_id: int, rating: int, note: str, day: str = "latest") -> Feedback:
    if rating not in (-1, 0, 1):
        raise ValueError("rating must be one of -1,0,1")
    target_day = resolve_feedback_day(user_id=user_id, day=day)

    with SessionLocal() as session:
        row = session.scalar(select(Feedback).where(Feedback.user_id == user_id, Feedback.day == target_day))
        if row is None:
            row = Feedback(user_id=user_id, day=target_day, rating=rating, notes=note or None)
            session.add(row)
        else:
            row.rating = rating
            row.notes = note or None
        session.commit()
        session.refresh(row)
        return row


def get_settings(user_id: int) -> dict:
    user, s = get_user_and_settings(user_id)
    return {
        "timezone": user.timezone,
        "home_lat": user.home_lat,
        "home_lon": user.home_lon,
        "day_start_local": s.day_start_local,
        "day_end_local": s.day_end_local,
        "buffer_minutes": s.buffer_minutes,
        "min_workout_minutes": s.min_workout_minutes,
        "morning_bias_weight": s.morning_bias_weight,
        "precip_threshold": s.precip_threshold,
        "wind_threshold_mph": s.wind_threshold_mph,
        "preferred_calendars_json": s.preferred_calendars_json,
    }


def update_settings(user_id: int, payload: dict) -> dict:
    with SessionLocal() as session:
        user = session.scalar(select(User).where(User.id == user_id))
        s = session.scalar(select(UserSettings).where(UserSettings.user_id == user_id))
        if user is None or s is None:
            raise RuntimeError("User/settings missing. Run init-db and configure-user first.")

        for key in ("timezone", "home_lat", "home_lon"):
            if key in payload and payload[key] is not None:
                setattr(user, key, payload[key])

        for key in (
            "day_start_local",
            "day_end_local",
            "buffer_minutes",
            "min_workout_minutes",
            "morning_bias_weight",
            "precip_threshold",
            "wind_threshold_mph",
            "preferred_calendars_json",
        ):
            if key in payload and payload[key] is not None:
                setattr(s, key, payload[key])

        session.commit()

    return get_settings(user_id)


def get_integrations_status(user_id: int) -> dict[str, bool]:
    with SessionLocal() as session:
        tokens = session.scalars(select(OAuthToken).where(OAuthToken.user_id == user_id)).all()
    providers = {t.provider for t in tokens}
    return {
        "google_connected": "google" in providers,
        "strava_connected": "strava" in providers,
    }


def get_feature_snapshot(user_id: int, day: date) -> dict:
    features, last_hard = compute_training_features(user_id=user_id, today=day)
    return {"features": features, "last_activity_was_hard": last_hard}
