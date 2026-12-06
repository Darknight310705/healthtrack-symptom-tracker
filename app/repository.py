"""Data-access functions for symptom logs.

Only this module talks to the ORM. Every query is built with SQLAlchemy's
expression language, so values are always sent as bound parameters (no
string-built SQL, no injection risk).
"""

from datetime import datetime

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
