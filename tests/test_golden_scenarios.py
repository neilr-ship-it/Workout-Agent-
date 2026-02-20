from datetime import date, datetime

from trainpilot.domain import TimeWindow, TrainingFeatures, WeatherBlock
from trainpilot.recommendation_engine import build_recommendation


def _window(start_h: int, start_m: int, end_h: int, end_m: int) -> TimeWindow:
    return TimeWindow(
        datetime(2026, 2, 21, start_h, start_m),
        datetime(2026, 2, 21, end_h, end_m),
    )


def _weather_rain_evening() -> list[WeatherBlock]:
    return [
        WeatherBlock(datetime(2026, 2, 21, 11, 0), datetime(2026, 2, 21, 15, 0), 0.1, 8, "Partly sunny"),
        WeatherBlock(datetime(2026, 2, 21, 17, 0), datetime(2026, 2, 21, 22, 0), 0.8, 14, "Rain likely"),
    ]


def test_busy_day_rain_evening_hard_yesterday_leans_easy_or_rest() -> None:
    rec = build_recommendation(
        features=TrainingFeatures(0, 260, 42.0, 1, 70),
        windows=[_window(12, 10, 12, 50)],
        weather_blocks=_weather_rain_evening(),
        last_activity_was_hard=True,
        today=date(2026, 2, 19),
        morning_bias_weight=0.25,
        precip_threshold=0.5,
        wind_threshold_mph=20,
    )
    assert rec.session_type in {"EASY", "REST"}


def test_open_day_no_hard_recent_recommends_hard() -> None:
    rec = build_recommendation(
        features=TrainingFeatures(2, 180, 28.0, 0, 55),
        windows=[_window(7, 0, 8, 0), _window(12, 0, 13, 0)],
        weather_blocks=_weather_rain_evening(),
        last_activity_was_hard=False,
        today=date(2026, 2, 19),
        morning_bias_weight=0.25,
        precip_threshold=0.5,
        wind_threshold_mph=20,
    )
    assert rec.session_type == "HARD"


def test_weekend_long_window_recommends_long() -> None:
    rec = build_recommendation(
        features=TrainingFeatures(1, 220, 33.0, 0, 60),
        windows=[_window(8, 0, 10, 0)],
        weather_blocks=_weather_rain_evening(),
        last_activity_was_hard=False,
        today=date(2026, 2, 21),  # Saturday
        morning_bias_weight=0.25,
        precip_threshold=0.5,
        wind_threshold_mph=20,
    )
    assert rec.session_type == "LONG"


def test_no_recent_workouts_recommends_easy_ramp_in() -> None:
    rec = build_recommendation(
        features=TrainingFeatures(10, 0, 0.0, 0, 0),
        windows=[_window(12, 0, 13, 0)],
        weather_blocks=[],
        last_activity_was_hard=False,
        today=date(2026, 2, 19),
        morning_bias_weight=0.25,
        precip_threshold=0.5,
        wind_threshold_mph=20,
    )
    assert rec.session_type == "EASY"


def test_hard_guardrail_blocks_third_hard_day() -> None:
    rec = build_recommendation(
        features=TrainingFeatures(2, 200, 30.0, 0, 60),
        windows=[_window(7, 0, 8, 0)],
        weather_blocks=[],
        last_activity_was_hard=False,
        today=date(2026, 2, 19),
        morning_bias_weight=0.25,
        precip_threshold=0.5,
        wind_threshold_mph=20,
        hard_streak_count=2,
    )
    assert rec.session_type == "EASY"
    assert any("guardrail" in t for t in rec.decision_trace_json)


def test_feedback_suppresses_hard() -> None:
    rec = build_recommendation(
        features=TrainingFeatures(2, 200, 30.0, 0, 60),
        windows=[_window(7, 0, 8, 0)],
        weather_blocks=[],
        last_activity_was_hard=False,
        today=date(2026, 2, 19),
        morning_bias_weight=0.25,
        precip_threshold=0.5,
        wind_threshold_mph=20,
        suppress_hard=True,
    )
    assert rec.session_type == "EASY"
