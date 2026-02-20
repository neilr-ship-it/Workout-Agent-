from __future__ import annotations

from datetime import date, timedelta

from trainpilot.domain import Recommendation, TimeWindow, TrainingFeatures
from trainpilot.weather_scoring import score_window_weather


def _fmt_time(dt) -> str:
    return dt.strftime("%I:%M %p").lstrip("0")


def choose_session_type(
    features: TrainingFeatures,
    last_activity_was_hard: bool,
    candidate_windows: list[TimeWindow],
    is_weekend: bool,
    suppress_hard: bool = False,
) -> tuple[str, list[str]]:
    trace: list[str] = []
    max_window = max((w.duration_minutes for w in candidate_windows), default=0)

    if features.hard_days_3d >= 2:
        trace.append("hard_days_3d>=2 -> REST")
        return "REST", trace

    if features.days_since_last_activity == 0 and last_activity_was_hard and max_window < 45:
        trace.append("hard yesterday + short windows -> REST")
        return "REST", trace

    if features.days_since_last_activity is None or features.days_since_last_activity >= 7:
        trace.append("no recent training -> EASY ramp-in")
        return "EASY", trace

    if max_window < 45:
        trace.append("packed day (<45min best window) -> EASY")
        return "EASY", trace

    if is_weekend and max_window >= 75 and features.long_run_7d < 75:
        trace.append("weekend + long window + no long run -> LONG")
        return "LONG", trace

    if suppress_hard:
        trace.append("feedback trend suppresses HARD -> EASY")
        return "EASY", trace

    if features.hard_days_3d == 0 and max_window >= 45:
        trace.append("no hard in 3d + >=45min window -> HARD")
        return "HARD", trace

    trace.append("default -> EASY")
    return "EASY", trace


def choose_duration(session_type: str, primary_window: TimeWindow | None) -> int:
    if session_type == "REST":
        return 0

    window = primary_window.duration_minutes if primary_window else 0
    if session_type == "EASY":
        return max(35, min(45, window or 35))
    if session_type == "HARD":
        return max(45, min(60, window or 45))
    if session_type == "LONG":
        return max(75, min(120, window or 75))
    return 35


def rank_windows(
    windows: list[TimeWindow],
    weather_blocks,
    morning_bias_weight: float,
    precip_threshold: float,
    wind_threshold_mph: int,
) -> list[tuple[TimeWindow, float, str]]:
    ranked: list[tuple[TimeWindow, float, str]] = []

    for window in windows:
        hour = window.start.hour + (window.start.minute / 60)
        morning_score = max(0.0, 1.0 - (hour / 24))
        weather_score, weather_note = score_window_weather(
            window,
            weather_blocks,
            precip_threshold,
            wind_threshold_mph,
        )
        final = (morning_bias_weight * morning_score) + ((1 - morning_bias_weight) * weather_score)
        ranked.append((window, final, weather_note))

    ranked.sort(key=lambda x: x[1], reverse=True)
    return ranked


def _window_slot(window: TimeWindow, duration_min: int) -> TimeWindow:
    if duration_min <= 0:
        return window
    slot_end = min(window.end, window.start + timedelta(minutes=duration_min))
    return TimeWindow(start=window.start, end=slot_end)


def build_recommendation(
    features: TrainingFeatures,
    windows: list[TimeWindow],
    weather_blocks,
    last_activity_was_hard: bool,
    today: date,
    morning_bias_weight: float,
    precip_threshold: float,
    wind_threshold_mph: int,
    suppress_hard: bool = False,
    hard_streak_count: int = 0,
) -> Recommendation:
    session_type, trace = choose_session_type(
        features=features,
        last_activity_was_hard=last_activity_was_hard,
        candidate_windows=windows,
        is_weekend=today.weekday() >= 5,
        suppress_hard=suppress_hard,
    )

    if session_type == "HARD" and hard_streak_count >= 2:
        trace.append("guardrail: >2 HARD back-to-back blocked -> EASY")
        session_type = "EASY"

    ranked = rank_windows(
        windows,
        weather_blocks,
        morning_bias_weight=morning_bias_weight,
        precip_threshold=precip_threshold,
        wind_threshold_mph=wind_threshold_mph,
    )
    full_primary = ranked[0][0] if ranked else None
    duration = choose_duration(session_type, full_primary)
    primary = _window_slot(full_primary, duration) if full_primary else None
    secondary = _window_slot(ranked[1][0], duration) if len(ranked) > 1 else None
    weather_note = ranked[0][2] if ranked else "No weather data"

    reasoning: list[str] = []
    if features.hard_days_3d >= 2:
        reasoning.append("Two hard days in the last 3 days")
    elif features.hard_days_3d == 0:
        reasoning.append("No hard day in the last 3 days")
    else:
        reasoning.append("One hard day in the last 3 days")

    if features.days_since_last_activity is None:
        reasoning.append("No recent activities found")
    elif features.days_since_last_activity == 0:
        reasoning.append("Trained today already")
    elif features.days_since_last_activity == 1:
        reasoning.append("Hard run yesterday" if last_activity_was_hard else "Trained yesterday")
    else:
        reasoning.append(f"{features.days_since_last_activity} days since last activity")

    if session_type == "EASY" and suppress_hard:
        reasoning.append("Recent negative feedback on weekday hard sessions")

    if primary and primary.duration_minutes < 45:
        reasoning.append("Busy schedule leaves only short windows")

    if primary:
        reasoning.append(f"best window {_fmt_time(primary.start)}-{_fmt_time(primary.end)}")

    confidence = 0.6 if windows else 0.45

    return Recommendation(
        session_type=session_type,
        duration_min=duration,
        primary_window=primary,
        secondary_window=secondary,
        weather_note=weather_note,
        reasoning=reasoning,
        features_json={
            "days_since_last_activity": features.days_since_last_activity,
            "total_duration_7d": features.total_duration_7d,
            "total_distance_7d": features.total_distance_7d,
            "hard_days_3d": features.hard_days_3d,
            "long_run_7d": features.long_run_7d,
        },
        decision_trace_json=trace,
        confidence=confidence,
    )
