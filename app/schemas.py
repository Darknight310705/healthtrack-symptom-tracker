"""Pydantic request/response models and the validation rules they enforce.

All input validation lives here so route handlers stay thin. The same
constants back the database constraints (see `app.constants`).
"""

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    StrictStr,
    StringConstraints,
    field_validator,
)
from pydantic_core import PydanticCustomError

from app.constants import (
    EARLIEST_TIMESTAMP,
    FUTURE_TIMESTAMP_TOLERANCE,
    MAX_PATIENT_ID_LENGTH,
    MAX_SYMPTOM_LENGTH,
    PATIENT_ID_PATTERN,
    SEVERITY_MAX,
    SEVERITY_MIN,
)
from app.timeutils import to_utc, utc_now

PatientId = Annotated[
    StrictStr,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=MAX_PATIENT_ID_LENGTH,
        pattern=PATIENT_ID_PATTERN,
    ),
]
SymptomText = Annotated[
    StrictStr,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_SYMPTOM_LENGTH),
]
# StrictInt rejects booleans, floats (5.5) and numeric strings ("5").
Severity = Annotated[StrictInt, Field(ge=SEVERITY_MIN, le=SEVERITY_MAX)]

SortOrder = Literal["asc", "desc"]
Trend = Literal["improving", "worsening", "stable", "insufficient_data"]

# Error type used for our own business-rule violations; its message is shown as-is.
RULE_ERROR_TYPE = "rule_violation"

FIELD_LABELS: dict[str, str] = {
    "patient_id": "Patient ID",
    "symptom": "Symptom description",
    "severity": "Severity",
    "timestamp": "Timestamp",
}

# Human-friendly messages for constraint violations, keyed by field name.
FIELD_ERROR_MESSAGES: dict[str, str] = {
    "patient_id": (
        f"Patient ID must be 1-{MAX_PATIENT_ID_LENGTH} characters using only letters, "
        "numbers, hyphens or underscores"
    ),
    "symptom": (
        f"Symptom description must be text of 1-{MAX_SYMPTOM_LENGTH} characters and cannot be blank"
    ),
    "severity": f"Severity must be an integer between {SEVERITY_MIN} and {SEVERITY_MAX}",
    "timestamp": "Timestamp must be an ISO 8601 date-time, e.g. 2026-01-31T14:30:00Z",
    "order": "Order must be either 'asc' or 'desc'",
}


class SymptomLogCreate(BaseModel):
    """Request body for logging a new symptom."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "patient_id": "patient-001",
                    "symptom": "Throbbing headache behind the eyes",
                    "severity": 6,
                    "timestamp": "2026-01-31T14:30:00+05:30",
                }
            ]
        },
    )

    patient_id: PatientId
    symptom: SymptomText
    severity: Severity
    timestamp: datetime | None = Field(
        default=None,
        description=(
            "When the symptom occurred (ISO 8601). Defaults to now. A value without an "
            "offset is interpreted as UTC. At most 5 minutes in the future."
        ),
    )

    @field_validator("timestamp", mode="before")
    @classmethod
    def _timestamp_must_be_a_string(cls, value: Any) -> Any:
        """Only accept ISO 8601 strings; reject numbers that Pydantic would treat as epochs."""
        if value is not None and not isinstance(value, str):
            raise PydanticCustomError("datetime_type", "Timestamp must be an ISO 8601 string")
        return value

    @field_validator("timestamp")
    @classmethod
    def _timestamp_in_allowed_range(cls, value: datetime | None) -> datetime | None:
        """Normalise to UTC and reject implausible dates (far future or before 1900)."""
        if value is None:
            return None
        value = to_utc(value)
        if value > utc_now() + FUTURE_TIMESTAMP_TOLERANCE:
            raise PydanticCustomError(RULE_ERROR_TYPE, "Timestamp cannot be in the future")
        if value < EARLIEST_TIMESTAMP:
            raise PydanticCustomError(
                RULE_ERROR_TYPE, "Timestamp cannot be earlier than 1900-01-01"
            )
        return value


class SymptomLogRead(BaseModel):
    """A stored symptom log as returned by the API (datetimes are UTC)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    patient_id: str
    symptom: str
    severity: int
    timestamp: datetime
    created_at: datetime


class SymptomHistory(BaseModel):
    """All symptom logs for one patient, in the requested order."""

    patient_id: str
    count: int
    items: list[SymptomLogRead]


class SymptomSummary(BaseModel):
    """Provider-facing insights for one patient."""

    patient_id: str
    count: int
    average_severity: float | None = Field(description="Mean severity, 1 decimal place.")
    max_severity: int | None
    latest_entry: SymptomLogRead | None
    most_common_symptom: str | None = Field(
        description="Most frequently logged symptom (case- and whitespace-insensitive)."
    )
    trend: Trend = Field(
        description=(
            "Direction of severity over the last 14 days from a least-squares fit; "
            "needs at least 3 entries in that window."
        )
    )


class ErrorDetail(BaseModel):
    """One problem with the request, tied to a field where possible."""

    field: str | None = None
    message: str


class ErrorBody(BaseModel):
    code: Literal["validation_error", "not_found", "http_error", "internal_error"]
    message: str
    details: list[ErrorDetail] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    """Envelope used for every error response the API returns."""

    error: ErrorBody
