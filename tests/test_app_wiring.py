"""Application wiring: startup table creation, the default DB dependency and column type edges."""

from datetime import UTC, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

import app.main as main_module
from app.database import UTCDateTime, get_db


def test_startup_creates_tables_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[bool] = []
    monkeypatch.setattr(main_module, "init_db", lambda: calls.append(True))

    with TestClient(main_module.create_app()):
        pass

    assert calls == [True]


def test_startup_can_skip_table_creation(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[bool] = []
    monkeypatch.setattr(main_module, "init_db", lambda: calls.append(True))

    with TestClient(main_module.create_app(create_tables=False)):
        pass

    assert calls == []


def test_get_db_yields_a_session_and_closes_it() -> None:
    generator = get_db()
    session = next(generator)
    assert isinstance(session, Session)
    with pytest.raises(StopIteration):
        next(generator)


@pytest.mark.parametrize("method", ["process_bind_param", "process_result_value"])
def test_utc_datetime_passes_none_through(method: str) -> None:
    assert getattr(UTCDateTime(), method)(None, dialect=None) is None


def test_utc_datetime_bind_converts_aware_value_to_naive_utc() -> None:
    value = datetime(2026, 1, 1, 12, 0, tzinfo=timezone(timedelta(hours=-5)))
    assert UTCDateTime().process_bind_param(value, dialect=None) == datetime(2026, 1, 1, 17, 0)


def test_utc_datetime_result_normalises_aware_values_from_tz_aware_backends() -> None:
    value = datetime(2026, 1, 1, 12, 0, tzinfo=timezone(timedelta(hours=2)))
    result = UTCDateTime().process_result_value(value, dialect=None)
    assert result == datetime(2026, 1, 1, 10, 0, tzinfo=UTC)
    assert result.tzinfo is UTC
