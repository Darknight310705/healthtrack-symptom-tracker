"""Domain constants shared by the database model, API schemas and services.

Keeping them in one place guarantees the DB constraint, the API validation and
the documentation can never drift apart.
"""

from datetime import UTC, datetime, timedelta
from typing import Final

SEVERITY_MIN: Final = 1
SEVERITY_MAX: Final = 10

MAX_PATIENT_ID_LENGTH: Final = 64
MAX_SYMPTOM_LENGTH: Final = 500
PATIENT_ID_PATTERN: Final = r"^[A-Za-z0-9_-]+$"

# Timestamps slightly in the future are tolerated to absorb client clock skew.
FUTURE_TIMESTAMP_TOLERANCE: Final = timedelta(minutes=5)
EARLIEST_TIMESTAMP: Final = datetime(1900, 1, 1, tzinfo=UTC)
