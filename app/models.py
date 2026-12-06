"""SQLAlchemy ORM models."""

from datetime import datetime

from sqlalchemy import CheckConstraint, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.constants import MAX_PATIENT_ID_LENGTH, MAX_SYMPTOM_LENGTH, SEVERITY_MAX, SEVERITY_MIN
from app.database import Base, UTCDateTime
from app.timeutils import utc_now


class SymptomLog(Base):
    """A single symptom reported by a patient at a point in time.

    `timestamp` is when the symptom occurred (supplied by the patient);
    `created_at` is when the record was stored (always set by the server).

    The composite index (patient_id, timestamp) serves the main read query -
    "all logs for patient X ordered by time" - with an index range scan and no
    separate sort step. Its leading column also covers plain patient_id
    lookups, so a second single-column index would be redundant.
    """

    __tablename__ = "symptom_logs"
    __table_args__ = (
        CheckConstraint(
            f"severity BETWEEN {SEVERITY_MIN} AND {SEVERITY_MAX}",
            name="ck_symptom_logs_severity_range",
        ),
        Index("ix_symptom_logs_patient_id_timestamp", "patient_id", "timestamp"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[str] = mapped_column(String(MAX_PATIENT_ID_LENGTH), nullable=False)
    symptom: Mapped[str] = mapped_column(String(MAX_SYMPTOM_LENGTH), nullable=False)
    severity: Mapped[int] = mapped_column(Integer, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=utc_now)
