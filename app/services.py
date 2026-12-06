"""Business logic that sits between the HTTP layer and the repository."""

from sqlalchemy.orm import Session

from app import repository
from app.models import SymptomLog
from app.schemas import SortOrder, SymptomHistory, SymptomLogCreate, SymptomLogRead
from app.timeutils import utc_now


def create_symptom_log(session: Session, payload: SymptomLogCreate) -> SymptomLog:
    """Persist a new symptom log, defaulting the occurrence time to "now" (UTC).

    The schema has already validated the payload and normalised any supplied
    timestamp to UTC.
    """
    return repository.add_symptom_log(
        session,
        patient_id=payload.patient_id,
        symptom=payload.symptom,
        severity=payload.severity,
        timestamp=payload.timestamp or utc_now(),
    )


def get_patient_history(session: Session, patient_id: str, order: SortOrder) -> SymptomHistory:
    """Build the history response for a patient (empty if they have no logs)."""
    logs = repository.list_by_patient(session, patient_id, order=order)
    return SymptomHistory(
        patient_id=patient_id,
        count=len(logs),
        items=[SymptomLogRead.model_validate(log) for log in logs],
    )
