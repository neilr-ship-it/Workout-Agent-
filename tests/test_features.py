from datetime import datetime

from trainpilot.features import is_hard_activity
from trainpilot.models import StravaActivity


def test_is_hard_activity_by_duration() -> None:
    activity = StravaActivity(
        user_id=1,
        activity_id=123,
        start_time=datetime(2026, 2, 19, 7, 0),
        activity_type="Run",
        duration_sec=3700,
        distance_m=9000.0,
    )
    assert is_hard_activity(activity)


def test_is_hard_activity_by_suffer_score() -> None:
    activity = StravaActivity(
        user_id=1,
        activity_id=124,
        start_time=datetime(2026, 2, 19, 7, 0),
        activity_type="Run",
        duration_sec=1800,
        distance_m=5000.0,
        suffer_score=45,
    )
    assert is_hard_activity(activity)
