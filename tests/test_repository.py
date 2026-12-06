"""Direct tests of the data-access layer (bypassing API validation)."""

from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import repository
from app.models import SymptomLog

T0 = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


def test_add_symptom_log_returns_persisted_row(db_session: Session) -> None:
    log = repository.add_symptom_log(
        db_session, patient_id="p1", symptom="Cough", severity=3, timestamp=T0
    )

    assert log.id is not None
    assert log.timestamp == T0
    assert log.created_at.tzinfo is not None


@pytest.mark.parametrize("severity", [0, 11])
def test_db_constraint_rejects_invalid_severity_even_without_api_validation(
    db_session: Session, severity: int
) -> None:
    """Defence in depth: the database itself refuses out-of-range severity."""
    with pytest.raises(IntegrityError):
        repository.add_symptom_log(
            db_session, patient_id="p1", symptom="Cough", severity=severity, timestamp=T0
        )

    # The failed transaction was rolled back and the session is usable again.
    assert db_session.scalar(select(func.count()).select_from(SymptomLog)) == 0


def test_list_by_patient_sorts_in_sql_with_id_tie_breaker(db_session: Session) -> None:
    later = repository.add_symptom_log(
        db_session, patient_id="p1", symptom="b", severity=2, timestamp=T0.replace(hour=13)
    )
    first_tie = repository.add_symptom_log(
        db_session, patient_id="p1", symptom="a1", severity=2, timestamp=T0
    )
    second_tie = repository.add_symptom_log(
        db_session, patient_id="p1", symptom="a2", severity=2, timestamp=T0
    )
    repository.add_symptom_log(db_session, patient_id="p2", symptom="x", severity=2, timestamp=T0)

    ascending = repository.list_by_patient(db_session, "p1")
    descending = repository.list_by_patient(db_session, "p1", order="desc")

    assert [log.id for log in ascending] == [first_tie.id, second_tie.id, later.id]
    assert [log.id for log in descending] == [later.id, second_tie.id, first_tie.id]


def test_list_by_patient_returns_empty_list_for_unknown_patient(db_session: Session) -> None:
    assert repository.list_by_patient(db_session, "nobody") == []
