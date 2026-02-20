from __future__ import annotations

from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

from sqlalchemy import select

from trainpilot.db import SessionLocal
from trainpilot.http import get_json
from trainpilot.models import StravaActivity
from trainpilot.oauth import get_valid_access_token
from trainpilot.timeutil import parse_iso_datetime, to_local_naive


def fetch_and_store_strava_activities(user_id: int, timezone_name: str, lookback_days: int = 14) -> int:
    token = get_valid_access_token(user_id=user_id, provider="strava")
    after = int((datetime.now(timezone.utc) - timedelta(days=lookback_days)).timestamp())

    query = urlencode({"after": after, "per_page": 100, "page": 1})
    url = f"https://www.strava.com/api/v3/athlete/activities?{query}"
    payload = get_json(url, headers={"Authorization": f"Bearer {token}"})

    count = 0
    with SessionLocal() as session:
        for item in payload:
            activity_id = int(item["id"])
            row = session.scalar(select(StravaActivity).where(StravaActivity.activity_id == activity_id))
            start_utc = parse_iso_datetime(item["start_date"])
            start_local = to_local_naive(start_utc, timezone_name)

            if row is None:
                row = StravaActivity(user_id=user_id, activity_id=activity_id)
                session.add(row)
                count += 1

            row.start_time = start_local
            row.activity_type = item.get("type", "Unknown")
            row.duration_sec = int(item.get("elapsed_time", 0))
            row.distance_m = float(item.get("distance", 0.0))
            row.avg_hr = item.get("average_heartrate")
            row.suffer_score = item.get("suffer_score")
            row.kudos_count = item.get("kudos_count")
            row.raw_json = item

        session.commit()
    return count
