"""Shared pytest fixtures.

Every test gets its own SQLite database file inside pytest's `tmp_path`, so
tests are isolated, order-independent and never touch `healthtrack.db`.
"""

from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.database import create_db_engine, create_session_factory, get_db, init_db
from app.main import create_app


@pytest.fixture
def engine(tmp_path) -> Iterator[Engine]:
    """A fresh engine pointing at an empty, fully migrated temp database."""
    test_engine = create_db_engine(f"sqlite:///{tmp_path / 'test.db'}")
    init_db(test_engine)
    yield test_engine
    test_engine.dispose()


@pytest.fixture
def session_factory(engine: Engine) -> sessionmaker[Session]:
    return create_session_factory(engine)


@pytest.fixture
def db_session(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    with session_factory() as session:
        yield session


@pytest.fixture
def app(session_factory: sessionmaker[Session]) -> FastAPI:
    """The real application, with `get_db` overridden to use the temp database."""
    application = create_app(create_tables=False)

    def override_get_db() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    application.dependency_overrides[get_db] = override_get_db
    return application


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client
