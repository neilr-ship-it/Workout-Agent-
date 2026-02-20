from sqlalchemy import inspect

from trainpilot.bootstrap import ensure_default_user
from trainpilot.db import engine, init_db


EXPECTED_TABLES = {
    "users",
    "user_settings",
    "oauth_tokens",
    "strava_activities",
    "calendar_busy_blocks",
    "weather_periods",
    "daily_recommendations",
    "feedback",
    "runs",
}


def test_init_db_creates_all_tables() -> None:
    init_db()
    inspector = inspect(engine)
    assert EXPECTED_TABLES.issubset(set(inspector.get_table_names()))


def test_default_user_bootstrap() -> None:
    init_db()
    user_id = ensure_default_user()
    assert user_id == 1
