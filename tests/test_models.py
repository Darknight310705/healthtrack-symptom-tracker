"""Tests for the SymptomLog model, its constraints and the UTC column type."""

from datetime import UTC, datetime, timedelta, timezone

import pytest
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.orm import Session

from app.models import SymptomLog

IST = timezone(timedelta(hours=5, minutes=30))


def make_log(**overrides: object) -> SymptomLog:
    fields: dict[str, object] = {
        "patient_id": "p1",
        "symptom": "Headache",
        "severity": 5,
        "timestamp": datetime(2026, 1, 1, 12, 0, tzinfo=UTC),
    }
    fields.update(overrides)
    return SymptomLog(**fields)


def test_valid_log_is_persisted_with_server_set_created_at(db_session: Session) -> None:
    log = make_log()
    db_session.add(log)
    db_session.commit()

    assert log.id is not None
    assert log.created_at.tzinfo is not None


@pytest.mark.parametrize("severity", [0, 11, -1])
def test_check_constraint_rejects_out_of_range_severity(db_session: Session, severity: int) -> None:
    db_session.add(make_log(severity=severity))
    with pytest.raises(IntegrityError):
        db_session.commit()


@pytest.mark.parametrize("severity", [1, 10])
def test_check_constraint_accepts_boundary_severity(db_session: Session, severity: int) -> None:
    db_session.add(make_log(severity=severity))
    db_session.commit()


def test_utc_datetime_round_trip_is_timezone_aware_utc(session_factory) -> None:
    occurred = datetime(2026, 3, 10, 14, 0, tzinfo=IST)

    with session_factory() as session:
        log = make_log(timestamp=occurred)
        session.add(log)
        session.commit()
        log_id = log.id

    # A brand-new session guarantees the value is read back from SQLite.
    with session_factory() as session:
        stored = session.scalars(select(SymptomLog).where(SymptomLog.id == log_id)).one()

    assert stored.timestamp.tzinfo is not None
    assert stored.timestamp.utcoffset() == timedelta(0)
    assert stored.timestamp == occurred  # same instant
    assert stored.timestamp == datetime(2026, 3, 10, 8, 30, tzinfo=UTC)


def test_naive_datetime_is_rejected_by_column_type(db_session: Session) -> None:
    db_session.add(make_log(timestamp=datetime(2026, 1, 1, 12, 0)))
    with pytest.raises(StatementError):
        db_session.commit()


def test_composite_patient_timestamp_index_exists(engine) -> None:
    indexes = {ix["name"]: ix["column_names"] for ix in inspect(engine).get_indexes("symptom_logs")}
    assert indexes["ix_symptom_logs_patient_id_timestamp"] == ["patient_id", "timestamp"]
