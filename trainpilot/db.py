from sqlalchemy import create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from trainpilot.config import settings

Base = declarative_base()

engine = create_engine(settings.database_url, future=True)
SessionLocal = sessionmaker(bind=engine, class_=Session, autoflush=False, autocommit=False)


def init_db() -> None:
    from trainpilot import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
