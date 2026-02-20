from datetime import date, datetime

import typer
from sqlalchemy import desc, select

from trainpilot.bootstrap import ensure_default_user
from trainpilot.calendar_ingestion import (
    fetch_and_store_calendar_busy_blocks,
    fetch_events_payload,
    fetch_freebusy_payload,
    fetch_google_calendar_list,
)
from trainpilot.config import settings
from trainpilot.db import SessionLocal, init_db
from trainpilot.domain import TimeWindow, TrainingFeatures, WeatherBlock
from trainpilot.generate import generate_daily_recommendation
from trainpilot.features import compute_training_features
from trainpilot.models import DailyRecommendation, Feedback, User, UserSettings
from trainpilot.oauth import (
    build_google_auth_url,
    build_strava_auth_url,
    exchange_google_code,
    exchange_strava_code,
    upsert_oauth_token,
)
from trainpilot.recommendation_engine import build_recommendation
from trainpilot.strava_ingestion import fetch_and_store_strava_activities
from trainpilot.weather_ingestion import fetch_and_store_weather_periods

app = typer.Typer(help="TrainPilot CLI")
auth_app = typer.Typer(help="OAuth helpers")
app.add_typer(auth_app, name="auth")


def _fmt_time(dt: datetime) -> str:
    return dt.strftime("%I:%M %p").lstrip("0")


def _resolve_day(day: str) -> date:
    if day == "today":
        return date.today()
    try:
        return datetime.strptime(day, "%Y-%m-%d").date()
    except ValueError as exc:
        raise typer.BadParameter("day must be 'today' or YYYY-MM-DD") from exc


def _resolve_feedback_day(day: str) -> date:
    if day in {"today", "latest"}:
        if day == "today":
            return date.today()
        with SessionLocal() as session:
            rec = session.scalar(
                select(DailyRecommendation)
                .where(DailyRecommendation.user_id == 1)
                .order_by(desc(DailyRecommendation.day))
            )
            if rec is None:
                return date.today()
            return rec.day
    return _resolve_day(day)


@app.command("init-db")
def init_db_command() -> None:
    init_db()
    user_id = ensure_default_user()
    typer.echo(f"Database initialized. Default user: {user_id}")


@app.command("configure-user")
def configure_user(
    timezone: str = settings.default_timezone,
    home_lat: float = settings.default_home_lat,
    home_lon: float = settings.default_home_lon,
    calendar_ids: str = settings.default_calendar_ids,
    day_start: str = "07:00",
    day_end: str = "21:00",
    buffer_minutes: int = 10,
    min_workout_minutes: int = 35,
) -> None:
    user_id = ensure_default_user()
    with SessionLocal() as session:
        user = session.scalar(select(User).where(User.id == user_id))
        if user is None:
            raise RuntimeError("Default user was not created")

        user.timezone = timezone
        user.home_lat = home_lat
        user.home_lon = home_lon

        parsed_calendar_ids = [c.strip() for c in calendar_ids.split(",") if c.strip()]
        user_settings = session.scalar(select(UserSettings).where(UserSettings.user_id == user_id))
        if user_settings is None:
            user_settings = UserSettings(
                user_id=user_id,
                preferred_calendars_json=parsed_calendar_ids or ["primary"],
            )
            session.add(user_settings)
        user_settings.day_start_local = day_start
        user_settings.day_end_local = day_end
        user_settings.buffer_minutes = buffer_minutes
        user_settings.min_workout_minutes = min_workout_minutes
        user_settings.preferred_calendars_json = parsed_calendar_ids or ["primary"]
        session.commit()

    typer.echo("User defaults updated")


@app.command("today")
def today() -> None:
    with SessionLocal() as session:
        rec = session.scalar(
            select(DailyRecommendation)
            .where(DailyRecommendation.user_id == 1)
            .order_by(desc(DailyRecommendation.day))
        )

    if rec is None:
        typer.echo("No recommendation generated yet. Next: implement provider ingestion + rules engine.")
        return

    if rec.recommended_duration_min > 0:
        session_text = f"{rec.recommended_session_type} {rec.recommended_duration_min} min"
    else:
        session_text = rec.recommended_session_type

    windows_text = "No window selected"
    if rec.primary_window_start and rec.primary_window_end:
        primary = f"{_fmt_time(rec.primary_window_start)}–{_fmt_time(rec.primary_window_end)}"
        if rec.secondary_window_start and rec.secondary_window_end:
            secondary = f"{_fmt_time(rec.secondary_window_start)}–{_fmt_time(rec.secondary_window_end)}"
            windows_text = f"{primary} / {secondary}"
        else:
            windows_text = primary

    reasoning = "; ".join(rec.reasoning_bullets) if rec.reasoning_bullets else "No reasoning captured"

    typer.echo(f"Recommended session: {session_text}")
    typer.echo(f"Best windows: {windows_text}")
    typer.echo(f"Weather note: {rec.weather_note or 'No weather note'}")
    typer.echo(f"Reasoning: {reasoning}")


@app.command("dry-run")
def dry_run() -> None:
    ensure_default_user()
    features = TrainingFeatures(
        days_since_last_activity=0,
        total_duration_7d=250,
        total_distance_7d=38.5,
        hard_days_3d=1,
        long_run_7d=70,
    )
    windows = [
        TimeWindow(start=datetime(2026, 2, 19, 12, 10), end=datetime(2026, 2, 19, 13, 5)),
        TimeWindow(start=datetime(2026, 2, 19, 18, 30), end=datetime(2026, 2, 19, 19, 20)),
    ]
    weather = [
        WeatherBlock(
            start=datetime(2026, 2, 19, 12, 0),
            end=datetime(2026, 2, 19, 15, 0),
            precip_prob=0.1,
            wind_speed_mph=8,
            short_forecast="Partly sunny",
        ),
        WeatherBlock(
            start=datetime(2026, 2, 19, 17, 0),
            end=datetime(2026, 2, 19, 21, 0),
            precip_prob=0.7,
            wind_speed_mph=14,
            short_forecast="Rain likely",
        ),
    ]
    rec = build_recommendation(
        features=features,
        windows=windows,
        weather_blocks=weather,
        last_activity_was_hard=True,
        today=date.today(),
        morning_bias_weight=0.25,
        precip_threshold=0.5,
        wind_threshold_mph=20,
    )

    with SessionLocal() as session:
        session.add(
            DailyRecommendation(
                user_id=1,
                day=date.today(),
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
        )
        session.commit()
    typer.echo("Dry-run recommendation saved. Run `trainpilot today` to view.")


@app.command("rate")
def rate(
    rating: int = typer.Option(..., "--rating", "-r"),
    note: str = typer.Option("", "--note", "-n"),
    day: str = typer.Option("latest", "--day"),
) -> None:
    if rating not in (-1, 0, 1):
        raise typer.BadParameter("rating must be one of: -1, 0, 1")
    target_day = _resolve_feedback_day(day)
    with SessionLocal() as session:
        row = session.scalar(select(Feedback).where(Feedback.user_id == 1, Feedback.day == target_day))
        if row is None:
            row = Feedback(user_id=1, day=target_day, rating=rating, notes=note or None)
            session.add(row)
        else:
            row.rating = rating
            row.notes = note or None
        session.commit()
    typer.echo(f"Feedback saved for {target_day.isoformat()}: rating={rating}")


@app.command("run-log")
def run_log(run_type: str, status: str) -> None:
    from trainpilot.models import RunLog

    with SessionLocal() as session:
        session.add(
            RunLog(
                started_at=datetime.utcnow(),
                run_type=run_type,
                status=status,
                details_json={},
            )
        )
        session.commit()
    typer.echo("Run log created")


@app.command("ingest-strava")
def ingest_strava(lookback_days: int = 14) -> None:
    ensure_default_user()
    with SessionLocal() as session:
        user = session.scalar(select(User).where(User.id == 1))
        if user is None:
            raise RuntimeError("User not found")
        timezone_name = user.timezone
    inserted = fetch_and_store_strava_activities(user_id=1, timezone_name=timezone_name, lookback_days=lookback_days)
    typer.echo(f"Strava ingestion complete. New activities: {inserted}")


@app.command("ingest-calendar")
def ingest_calendar(day: str = "today") -> None:
    ensure_default_user()
    target_day = _resolve_day(day)
    with SessionLocal() as session:
        user = session.scalar(select(User).where(User.id == 1))
        settings_row = session.scalar(select(UserSettings).where(UserSettings.user_id == 1))
        if user is None or settings_row is None:
            raise RuntimeError("User/settings not found")
        timezone_name = user.timezone
        calendar_ids = settings_row.preferred_calendars_json or ["primary"]

    count = fetch_and_store_calendar_busy_blocks(
        user_id=1,
        timezone_name=timezone_name,
        calendar_ids=calendar_ids,
        day=target_day,
    )
    typer.echo(f"Calendar ingestion complete. Busy blocks: {count}")


@app.command("calendar-list")
def calendar_list() -> None:
    ensure_default_user()
    calendars = fetch_google_calendar_list(user_id=1)
    if not calendars:
        typer.echo("No calendars returned from Google Calendar API.")
        return
    for item in calendars:
        cal_id = item.get("id", "")
        summary = item.get("summary", "")
        primary = item.get("primary", False)
        selected = item.get("selected", False)
        typer.echo(f"id={cal_id} | summary={summary} | primary={primary} | selected={selected}")


@app.command("freebusy-debug")
def freebusy_debug(day: str = "today") -> None:
    ensure_default_user()
    target_day = _resolve_day(day)
    with SessionLocal() as session:
        user = session.scalar(select(User).where(User.id == 1))
        settings_row = session.scalar(select(UserSettings).where(UserSettings.user_id == 1))
        if user is None or settings_row is None:
            raise RuntimeError("User/settings not found")
        timezone_name = user.timezone
        calendar_ids = settings_row.preferred_calendars_json or ["primary"]

    payload = fetch_freebusy_payload(
        user_id=1,
        timezone_name=timezone_name,
        calendar_ids=calendar_ids,
        day=target_day,
    )
    calendars = payload.get("calendars", {})
    typer.echo(f"FreeBusy debug for {target_day.isoformat()} calendars={calendar_ids}")
    for cal_id, cal_payload in calendars.items():
        blocks = cal_payload.get("busy", [])
        typer.echo(f"- {cal_id}: busy_count={len(blocks)}")
        for block in blocks[:10]:
            typer.echo(f"  {block.get('start')} -> {block.get('end')}")


@app.command("events-debug")
def events_debug(day: str = "today") -> None:
    ensure_default_user()
    target_day = _resolve_day(day)
    with SessionLocal() as session:
        user = session.scalar(select(User).where(User.id == 1))
        settings_row = session.scalar(select(UserSettings).where(UserSettings.user_id == 1))
        if user is None or settings_row is None:
            raise RuntimeError("User/settings not found")
        timezone_name = user.timezone
        calendar_ids = settings_row.preferred_calendars_json or ["primary"]

    payload = fetch_events_payload(
        user_id=1,
        timezone_name=timezone_name,
        calendar_ids=calendar_ids,
        day=target_day,
    )
    typer.echo(f"Events debug for {target_day.isoformat()} calendars={calendar_ids}")
    for cal_id, items in payload.items():
        typer.echo(f"- {cal_id}: event_count={len(items)}")
        for item in items[:15]:
            start = item.get("start", {})
            end = item.get("end", {})
            typer.echo(
                "  "
                + f"{item.get('summary','(no summary)')} | "
                + f"start={start.get('dateTime') or start.get('date')} | "
                + f"end={end.get('dateTime') or end.get('date')} | "
                + f"transparency={item.get('transparency','opaque')} | "
                + f"status={item.get('status','confirmed')}"
            )


@app.command("ingest-weather")
def ingest_weather(day: str = "today") -> None:
    ensure_default_user()
    target_day = _resolve_day(day)
    with SessionLocal() as session:
        user = session.scalar(select(User).where(User.id == 1))
        if user is None or user.home_lat is None or user.home_lon is None:
            raise RuntimeError("User/home location not configured")
        timezone_name = user.timezone
        lat = user.home_lat
        lon = user.home_lon

    count = fetch_and_store_weather_periods(user_id=1, day=target_day, lat=lat, lon=lon, timezone_name=timezone_name)
    typer.echo(f"Weather ingestion complete. Periods stored: {count}")


@app.command("features")
def features(day: str = "today") -> None:
    ensure_default_user()
    values, last_hard = compute_training_features(user_id=1, today=_resolve_day(day))
    typer.echo(f"Features: {values}")
    typer.echo(f"Last activity was hard: {last_hard}")


@app.command("generate")
def generate(day: str = "today") -> None:
    ensure_default_user()
    generate_daily_recommendation(user_id=1, day=_resolve_day(day))
    typer.echo("Recommendation generated. Run `trainpilot today`.")


@app.command("refresh-all")
def refresh_all(day: str = "today") -> None:
    target_day = _resolve_day(day)
    ingest_strava()
    ingest_calendar(day=target_day.isoformat())
    ingest_weather(day=target_day.isoformat())
    generate(day=target_day.isoformat())


@auth_app.command("google-url")
def google_url() -> None:
    if not settings.google_client_id or not settings.google_client_secret:
        raise typer.BadParameter("Set TRAINPILOT_GOOGLE_CLIENT_ID and TRAINPILOT_GOOGLE_CLIENT_SECRET in .env")
    typer.echo(build_google_auth_url())


@auth_app.command("strava-url")
def strava_url() -> None:
    if not settings.strava_client_id or not settings.strava_client_secret:
        raise typer.BadParameter("Set TRAINPILOT_STRAVA_CLIENT_ID and TRAINPILOT_STRAVA_CLIENT_SECRET in .env")
    typer.echo(build_strava_auth_url())


@auth_app.command("google-exchange")
def google_exchange(code: str) -> None:
    ensure_default_user()
    token = exchange_google_code(code)
    upsert_oauth_token(user_id=1, provider="google", token_response=token)
    typer.echo("Google token saved")


@auth_app.command("strava-exchange")
def strava_exchange(code: str) -> None:
    ensure_default_user()
    token = exchange_strava_code(code)
    upsert_oauth_token(user_id=1, provider="strava", token_response=token)
    typer.echo("Strava token saved")
