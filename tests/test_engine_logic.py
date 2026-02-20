from datetime import date, datetime

from trainpilot.domain import BusyBlock, TimeWindow, TrainingFeatures, WeatherBlock
from trainpilot.recommendation_engine import build_recommendation
from trainpilot.windowing import compute_free_windows, inflate_busy_blocks


def test_free_windows_with_buffer() -> None:
    day_start = datetime(2026, 2, 19, 7, 0)
    day_end = datetime(2026, 2, 19, 21, 0)
    busy = [BusyBlock(datetime(2026, 2, 19, 9, 0), datetime(2026, 2, 19, 10, 0))]
    inflated = inflate_busy_blocks(busy, buffer_minutes=10)

    windows = compute_free_windows(day_start, day_end, inflated, min_workout_minutes=35)
    assert windows[0] == TimeWindow(datetime(2026, 2, 19, 7, 0), datetime(2026, 2, 19, 8, 50))


def test_recommend_rest_after_hard_cluster() -> None:
    features = TrainingFeatures(
        days_since_last_activity=0,
        total_duration_7d=200,
        total_distance_7d=30.0,
        hard_days_3d=2,
        long_run_7d=65,
    )
    windows = [TimeWindow(datetime(2026, 2, 19, 12, 0), datetime(2026, 2, 19, 13, 0))]
    weather = [WeatherBlock(datetime(2026, 2, 19, 12, 0), datetime(2026, 2, 19, 18, 0), 0.1, 8, "Sunny")]

    rec = build_recommendation(
        features=features,
        windows=windows,
        weather_blocks=weather,
        last_activity_was_hard=True,
        today=date(2026, 2, 19),
        morning_bias_weight=0.25,
        precip_threshold=0.5,
        wind_threshold_mph=20,
    )

    assert rec.session_type == "REST"
    assert any("hard_days_3d>=2" in t for t in rec.decision_trace_json)
