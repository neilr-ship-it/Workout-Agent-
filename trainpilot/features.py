from __future__ import annotations

from datetime import date, datetime, timedelta

from sqlalchemy import desc, select

from trainpilot.db import SessionLocal
from trainpilot.models import StravaActivity


def is_hard_activity(activity: StravaActivity) -> bool:
    if activity.suffer_score is not None and activity.suffer_score >= 40:
        return True
    if activity.duration_sec >= 3600:
        return True
    if activity.activity_type.lower() in {"race", "workout"}:
        return True
    return False


def compute_training_features(user_id: int, today: date) -> tuple[dict, bool]:
    start_7d = datetime.combine(today - timedelta(days=7), datetime.min.time())
    start_3d = datetime.combine(today - timedelta(days=3), datetime.min.time())

    with SessionLocal() as session:
        activities = session.scalars(
            select(StravaActivity)
            .where(StravaActivity.user_id == user_id)
            .order_by(desc(StravaActivity.start_time))
        ).all()

    last_activity = activities[0] if activities else None
    last_activity_hard = is_hard_activity(last_activity) if last_activity else False

    recent_7d = [a for a in activities if a.start_time >= start_7d]
    recent_3d = [a for a in activities if a.start_time >= start_3d]

    days_since_last = None
    if last_activity is not None:
        days_since_last = (today - last_activity.start_time.date()).days

    features = {
        "days_since_last_activity": days_since_last,
        "total_duration_7d": int(sum(a.duration_sec for a in recent_7d) // 60),
        "total_distance_7d": round(sum(a.distance_m for a in recent_7d) / 1000, 2),
        "hard_days_3d": sum(1 for a in recent_3d if is_hard_activity(a)),
        "long_run_7d": int(max((a.duration_sec for a in recent_7d), default=0) // 60),
    }
    return features, last_activity_hard
