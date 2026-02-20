from __future__ import annotations

from datetime import date, datetime, time
from urllib.parse import quote, urlencode
from zoneinfo import ZoneInfo

from sqlalchemy import delete

from trainpilot.db import SessionLocal
from trainpilot.http import get_json, post_json
from trainpilot.models import CalendarBusyBlock
from trainpilot.oauth import get_valid_access_token
from trainpilot.timeutil import parse_iso_datetime, to_local_naive


def fetch_freebusy_payload(user_id: int, timezone_name: str, calendar_ids: list[str], day: date) -> dict:
    token = get_valid_access_token(user_id=user_id, provider="google")

    tz = ZoneInfo(timezone_name)
    day_start_local = datetime.combine(day, time.min).replace(tzinfo=tz)
    day_end_local = datetime.combine(day, time.max).replace(tzinfo=tz)

    return post_json(
        "https://www.googleapis.com/calendar/v3/freeBusy",
        {
            "timeMin": day_start_local.astimezone(ZoneInfo("UTC")).isoformat(),
            "timeMax": day_end_local.astimezone(ZoneInfo("UTC")).isoformat(),
            "timeZone": timezone_name,
            "items": [{"id": c} for c in calendar_ids],
        },
        headers={"Authorization": f"Bearer {token}"},
    )


def fetch_google_calendar_list(user_id: int) -> list[dict]:
    token = get_valid_access_token(user_id=user_id, provider="google")
    payload = get_json(
        "https://www.googleapis.com/calendar/v3/users/me/calendarList",
        headers={"Authorization": f"Bearer {token}"},
    )
    return payload.get("items", [])


def _day_bounds(day: date, timezone_name: str) -> tuple[datetime, datetime]:
    tz = ZoneInfo(timezone_name)
    start = datetime.combine(day, time.min).replace(tzinfo=tz)
    end = datetime.combine(day, time.max).replace(tzinfo=tz)
    return start, end


def _parse_event_time(payload: dict, timezone_name: str) -> tuple[datetime, datetime] | None:
    start = payload.get("start", {})
    end = payload.get("end", {})

    if "dateTime" in start and "dateTime" in end:
        start_local = to_local_naive(parse_iso_datetime(start["dateTime"]), timezone_name)
        end_local = to_local_naive(parse_iso_datetime(end["dateTime"]), timezone_name)
        if end_local <= start_local:
            return None
        return start_local, end_local

    if "date" in start and "date" in end:
        # Google all-day events use an exclusive end date.
        start_date = datetime.strptime(start["date"], "%Y-%m-%d")
        end_date = datetime.strptime(end["date"], "%Y-%m-%d")
        if end_date <= start_date:
            return None
        return start_date, end_date

    return None


def fetch_events_payload(user_id: int, timezone_name: str, calendar_ids: list[str], day: date) -> dict[str, list[dict]]:
    token = get_valid_access_token(user_id=user_id, provider="google")
    start, end = _day_bounds(day, timezone_name)
    time_min = start.astimezone(ZoneInfo("UTC")).isoformat()
    time_max = end.astimezone(ZoneInfo("UTC")).isoformat()

    headers = {"Authorization": f"Bearer {token}"}
    by_calendar: dict[str, list[dict]] = {}

    for cal_id in calendar_ids:
        encoded_id = quote(cal_id, safe="")
        query = urlencode(
            {
                "timeMin": time_min,
                "timeMax": time_max,
                "singleEvents": "true",
                "orderBy": "startTime",
                "maxResults": 2500,
            }
        )
        url = f"https://www.googleapis.com/calendar/v3/calendars/{encoded_id}/events?{query}"
        payload = get_json(url, headers=headers)
        by_calendar[cal_id] = payload.get("items", [])

    return by_calendar


def fetch_and_store_calendar_busy_blocks(
    user_id: int,
    timezone_name: str,
    calendar_ids: list[str],
    day: date,
) -> int:
    events_by_calendar = fetch_events_payload(
        user_id=user_id,
        timezone_name=timezone_name,
        calendar_ids=calendar_ids,
        day=day,
    )

    rows_to_write: list[CalendarBusyBlock] = []
    for cal_id, items in events_by_calendar.items():
        for item in items:
            if item.get("status") == "cancelled":
                continue
            if item.get("transparency") == "transparent":
                # Explicitly marked as "Free" on Google Calendar.
                continue

            parsed = _parse_event_time(item, timezone_name)
            if parsed is None:
                continue
            start_local, end_local = parsed

            rows_to_write.append(
                CalendarBusyBlock(
                    user_id=user_id,
                    day=day,
                    start_time=start_local,
                    end_time=end_local,
                    source_calendar=cal_id,
                )
            )

    with SessionLocal() as session:
        session.execute(delete(CalendarBusyBlock).where(CalendarBusyBlock.user_id == user_id, CalendarBusyBlock.day == day))
        session.add_all(rows_to_write)
        session.commit()

    return len(rows_to_write)
