"""Database engine, session handling and custom column types.

The engine is created lazily by SQLAlchemy: building it does not open a
connection or create the SQLite file, so importing this module is side-effect
free. Tables are created explicitly through `init_db()`.
"""

from collections.abc import Iterator
from datetime import UTC, datetime

from sqlalchemy import DateTime, Dialect, Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.types import TypeDecorator

from app.config import get_settings


class Base(DeclarativeBase):
    """Declarative base class for all ORM models."""


class UTCDateTime(TypeDecorator[datetime]):
    """Store datetimes as naive UTC and return them as timezone-aware UTC.

    SQLite has no timezone-aware datetime type and silently drops `tzinfo`.
    Without this decorator a value written as 14:00+05:30 would be read back as
    a naive 14:00 - a different instant. We therefore convert to UTC before
    writing and re-attach the UTC offset after reading.
    """

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("Naive datetimes are ambiguous; pass a timezone-aware datetime.")
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


def create_db_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy engine, applying SQLite-specific options when needed."""
    connect_args: dict[str, object] = {}
    if database_url.startswith("sqlite"):
        # FastAPI may run a request's dependencies and handler on different threads.
        connect_args["check_same_thread"] = False
    return create_engine(database_url, connect_args=connect_args)


def create_session_factory(bind: Engine) -> sessionmaker[Session]:
    """Return a session factory bound to the given engine."""
    return sessionmaker(bind=bind, autoflush=False, expire_on_commit=False)


engine = create_db_engine(get_settings().database_url)
SessionLocal = create_session_factory(engine)


def init_db(bind: Engine | None = None) -> None:
    """Create all tables that do not exist yet (idempotent)."""
    # Import models so they are registered on Base.metadata before create_all.
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=bind or engine)


def get_db() -> Iterator[Session]:
    """FastAPI dependency yielding a session that is always closed afterwards."""
    with SessionLocal() as session:
        yield session
