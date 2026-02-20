from sqlalchemy import select

from trainpilot.config import settings
from trainpilot.db import SessionLocal
from trainpilot.models import User, UserSettings


def ensure_default_user() -> int:
    with SessionLocal() as session:
        user = session.scalar(select(User).where(User.id == 1))
        if user is None:
            user = User(
                id=1,
                timezone=settings.default_timezone,
                home_lat=settings.default_home_lat,
                home_lon=settings.default_home_lon,
            )
            session.add(user)
            session.flush()
        if user.settings is None:
            calendar_ids = [c.strip() for c in settings.default_calendar_ids.split(",") if c.strip()]
            session.add(
                UserSettings(
                    user_id=user.id,
                    preferred_calendars_json=calendar_ids or ["primary"],
                )
            )
        session.commit()
        return user.id
