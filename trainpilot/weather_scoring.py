from __future__ import annotations

from trainpilot.domain import TimeWindow, WeatherBlock


def _overlap_minutes(a: TimeWindow, b: WeatherBlock) -> int:
    start = max(a.start, b.start)
    end = min(a.end, b.end)
    if end <= start:
        return 0
    return int((end - start).total_seconds() // 60)


def score_window_weather(
    window: TimeWindow,
    weather_blocks: list[WeatherBlock],
    precip_threshold: float,
    wind_threshold_mph: int,
) -> tuple[float, str]:
    total = max(window.duration_minutes, 1)
    precip_penalty = 0.0
    wind_penalty = 0.0
    tags: list[str] = []

    for block in weather_blocks:
        overlap = _overlap_minutes(window, block)
        if overlap == 0:
            continue
        ratio = overlap / total

        if block.precip_prob is not None and block.precip_prob >= precip_threshold:
            precip_penalty += ratio
            tags.append("rain risk")
        if block.wind_speed_mph is not None and block.wind_speed_mph >= wind_threshold_mph:
            wind_penalty += ratio
            tags.append("windy")

    score = max(0.0, 1.0 - (0.7 * precip_penalty + 0.3 * wind_penalty))
    note = "Outdoor-friendly"
    if score < 0.5:
        note = "Indoor-preferred"
    elif score < 0.75:
        note = "Mixed conditions"

    if tags:
        note = f"{note} ({', '.join(sorted(set(tags)))})"

    return score, note
