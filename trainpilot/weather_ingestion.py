from __future__ import annotations

import re
from datetime import date, datetime, timedelta

from sqlalchemy import delete, and_

from trainpilot.db import SessionLocal
from trainpilot.http import get_json
from trainpilot.models import WeatherPeriod
from trainpilot.timeutil import parse_iso_datetime, to_local_naive


def _parse_wind_speed_mph(wind_speed_text: str | None) -> float | None:
    if not wind_speed_text:
        return None
    matches = re.findall(r"\d+", wind_speed_text)
    if not matches:
        return None
    return float(max(int(m) for m in matches))


def fetch_and_store_weather_periods(user_id: int, day: date, lat: float, lon: float, timezone_name: str) -> int:
    points = get_json(f"https://api.weather.gov/points/{lat},{lon}")
    forecast_url = points["properties"]["forecast"]
    forecast = get_json(forecast_url)

    rows: list[WeatherPeriod] = []
    for p in forecast.get("properties", {}).get("periods", []):
        start_local = to_local_naive(parse_iso_datetime(p["startTime"]), timezone_name)
        end_local = to_local_naive(parse_iso_datetime(p["endTime"]), timezone_name)
        if start_local.date() != day and end_local.date() != day:
            continue
        rows.append(
            WeatherPeriod(
                user_id=user_id,
                period_start=start_local,
                period_end=end_local,
                temp_f=float(p["temperature"]) if p.get("temperature") is not None else None,
                precip_prob=float(p.get("probabilityOfPrecipitation", {}).get("value")) / 100
                if p.get("probabilityOfPrecipitation", {}).get("value") is not None
                else None,
                wind_speed_mph=_parse_wind_speed_mph(p.get("windSpeed")),
                short_forecast=p.get("shortForecast"),
                raw_json=p,
            )
        )

    day_start = datetime(day.year, day.month, day.day, 0, 0, 0)
    day_end = day_start + timedelta(days=1)

    with SessionLocal() as session:
        session.execute(
            delete(WeatherPeriod).where(
                and_(
                    WeatherPeriod.user_id == user_id,
                    WeatherPeriod.period_start >= day_start,
                    WeatherPeriod.period_start < day_end,
                )
            )
        )
        session.add_all(rows)
        session.commit()

    return len(rows)
