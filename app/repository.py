"""Data-access functions for symptom logs.

Only this module talks to the ORM. Every query is built with SQLAlchemy's
expression language, so values are always sent as bound parameters (no
string-built SQL, no injection risk).
"""

from datetime import datetime
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import SymptomLog


def add_symptom_log(
    session: Session,
    *,
    patient_id: str,
    symptom: str,
    severity: int,
    timestamp: datetime,
) -> SymptomLog:
    """Insert a symptom log, commit, and return it with its generated fields."""
    log = SymptomLog(patient_id=patient_id, symptom=symptom, severity=severity, timestamp=timestamp)
    session.add(log)
    try:
        session.commit()
    except Exception:
        session.rollback()
        raise
    session.refresh(log)
    return log


def list_by_patient(
    session: Session, patient_id: str, *, order: Literal["asc", "desc"] = "asc"
) -> list[SymptomLog]:
    """Return all logs for one patient, sorted by occurrence time in the database.

    `id` is a deterministic tie-breaker for entries with identical timestamps,
    so pagination or repeated reads never shuffle equal rows. The composite
    (patient_id, timestamp) index lets SQLite satisfy filter + sort together.
    """
    if order == "desc":
        ordering = (SymptomLog.timestamp.desc(), SymptomLog.id.desc())
    else:
        ordering = (SymptomLog.timestamp.asc(), SymptomLog.id.asc())
    statement = select(SymptomLog).where(SymptomLog.patient_id == patient_id).order_by(*ordering)
    return list(session.scalars(statement))
