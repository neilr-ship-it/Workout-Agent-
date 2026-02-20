from __future__ import annotations

from datetime import date, datetime
from datetime import timedelta

from sqlalchemy import delete, select

from trainpilot.db import SessionLocal
from trainpilot.domain import BusyBlock, TimeWindow, TrainingFeatures, WeatherBlock
from trainpilot.features import compute_training_features
from trainpilot.models import CalendarBusyBlock, DailyRecommendation, Feedback, User, UserSettings, WeatherPeriod
from trainpilot.recommendation_engine import build_recommendation
from trainpilot.windowing import compute_free_windows, inflate_busy_blocks


def _parse_hhmm(day: date, hhmm: str) -> datetime:
    h, m = hhmm.split(":")
    return datetime(day.year, day.month, day.day, int(h), int(m))


def generate_daily_recommendation(user_id: int, day: date) -> DailyRecommendation:
    day_start = datetime(day.year, day.month, day.day, 0, 0, 0)
    day_end = datetime(day.year, day.month, day.day, 23, 59, 59)

    with SessionLocal() as session:
        user = session.scalar(select(User).where(User.id == user_id))
        settings = session.scalar(select(UserSettings).where(UserSettings.user_id == user_id))
        if user is None or settings is None:
            raise RuntimeError("User/settings missing. Run init-db and configure-user first.")

        busy_rows = session.scalars(
            select(CalendarBusyBlock).where(CalendarBusyBlock.user_id == user_id, CalendarBusyBlock.day == day)
        ).all()
        weather_rows = session.scalars(
            select(WeatherPeriod).where(
                WeatherPeriod.user_id == user_id,
                WeatherPeriod.period_start >= day_start,
                WeatherPeriod.period_start <= day_end,
            )
        ).all()
        recent_recs = session.scalars(
            select(DailyRecommendation)
            .where(DailyRecommendation.user_id == user_id, DailyRecommendation.day < day)
            .order_by(DailyRecommendation.day.desc())
            .limit(2)
        ).all()
        feedback_since = day - timedelta(days=28)
        recent_feedback = session.scalars(
            select(Feedback).where(Feedback.user_id == user_id, Feedback.day >= feedback_since, Feedback.rating == -1)
        ).all()
        recs_28d = session.scalars(
            select(DailyRecommendation).where(DailyRecommendation.user_id == user_id, DailyRecommendation.day >= feedback_since)
        ).all()

    features_raw, last_activity_was_hard = compute_training_features(user_id=user_id, today=day)
    features = TrainingFeatures(
        days_since_last_activity=features_raw["days_since_last_activity"],
        total_duration_7d=features_raw["total_duration_7d"],
        total_distance_7d=features_raw["total_distance_7d"],
        hard_days_3d=features_raw["hard_days_3d"],
        long_run_7d=features_raw["long_run_7d"],
    )

    busy_blocks = [BusyBlock(start=r.start_time, end=r.end_time) for r in busy_rows]
    inflated = inflate_busy_blocks(busy_blocks, buffer_minutes=settings.buffer_minutes)

    day_start = _parse_hhmm(day, settings.day_start_local)
    day_end = _parse_hhmm(day, settings.day_end_local)
    windows: list[TimeWindow] = compute_free_windows(
        day_start=day_start,
        day_end=day_end,
        busy_blocks=inflated,
        min_workout_minutes=settings.min_workout_minutes,
    )

    weather_blocks = [
        WeatherBlock(
            start=w.period_start,
            end=w.period_end,
            precip_prob=w.precip_prob,
            wind_speed_mph=w.wind_speed_mph,
            short_forecast=w.short_forecast or "",
        )
        for w in weather_rows
    ]

    rec = build_recommendation(
        features=features,
        windows=windows,
        weather_blocks=weather_blocks,
        last_activity_was_hard=last_activity_was_hard,
        today=day,
        morning_bias_weight=settings.morning_bias_weight,
        precip_threshold=settings.precip_threshold,
        wind_threshold_mph=settings.wind_threshold_mph,
        suppress_hard=_should_suppress_hard_for_feedback(recent_feedback, recs_28d),
        hard_streak_count=_hard_streak_count(recent_recs),
    )

    row = DailyRecommendation(
        user_id=user_id,
        day=day,
        recommended_session_type=rec.session_type,
        recommended_duration_min=rec.duration_min,
        primary_window_start=rec.primary_window.start if rec.primary_window else None,
        primary_window_end=rec.primary_window.end if rec.primary_window else None,
        secondary_window_start=rec.secondary_window.start if rec.secondary_window else None,
        secondary_window_end=rec.secondary_window.end if rec.secondary_window else None,
        weather_note=rec.weather_note,
        reasoning_bullets=rec.reasoning,
        features_json=rec.features_json,
        decision_trace_json=rec.decision_trace_json,
        confidence=rec.confidence,
    )

    with SessionLocal() as session:
        session.execute(
            delete(DailyRecommendation).where(DailyRecommendation.user_id == user_id, DailyRecommendation.day == day)
        )
        session.add(row)
        session.commit()

    return row


def _hard_streak_count(previous_recs: list[DailyRecommendation]) -> int:
    streak = 0
    for rec in previous_recs:
        if rec.recommended_session_type == "HARD":
            streak += 1
        else:
            break
    return streak


def _should_suppress_hard_for_feedback(recent_feedback: list[Feedback], recent_recs: list[DailyRecommendation]) -> bool:
    rec_by_day = {r.day: r for r in recent_recs}
    hard_weekday_negative = 0
    for fb in recent_feedback:
        rec = rec_by_day.get(fb.day)
        if rec is None:
            continue
        if rec.recommended_session_type == "HARD" and fb.day.weekday() < 5:
            hard_weekday_negative += 1
    return hard_weekday_negative >= 2
