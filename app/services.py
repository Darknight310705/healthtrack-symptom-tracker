"""Business logic that sits between the HTTP layer and the repository."""

from sqlalchemy.orm import Session

from app import repository
from app.models import SymptomLog
from app.schemas import SymptomLogCreate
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
