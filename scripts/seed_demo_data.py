"""Insert realistic demo data for two patients over the last ~3 weeks.

Usage (from the project root, with the virtualenv active)::

    python scripts/seed_demo_data.py

It writes to the database in DATABASE_URL (default: ./healthtrack.db).
Re-running replaces the demo patients' entries instead of duplicating them;
data for any other patient is left untouched.

- patient-001: migraines that improve over time  -> trend "improving"
- patient-002: a respiratory illness getting worse -> trend "worsening"
"""

import random
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

# Allow `python scripts/seed_demo_data.py` without installing the package.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.config import get_settings
from app.constants import SEVERITY_MAX, SEVERITY_MIN
from app.database import SessionLocal, engine, init_db
from app.models import SymptomLog
from app.timeutils import utc_now

DAYS_OF_HISTORY = 21
RANDOM_SEED = 42  # fixed so every run produces the same demo story


@dataclass(frozen=True)
class DemoPatient:
    patient_id: str
    symptoms: tuple[str, ...]
    start_severity: float
    end_severity: float


DEMO_PATIENTS = (
    DemoPatient(
        patient_id="patient-001",
        symptoms=(
            "Migraine",
            "Throbbing headache behind the eyes",
            "Migraine",
            "Nausea",
            "Sensitivity to light",
        ),
        start_severity=8.5,
        end_severity=2.5,
    ),
    DemoPatient(
        patient_id="patient-002",
        symptoms=(
            "Dry cough",
            "Fatigue",
            "Dry cough",
            "Shortness of breath",
            "Chest tightness",
        ),
        start_severity=2.0,
        end_severity=7.5,
    ),
)


def build_logs(patient: DemoPatient, now: datetime, rng: random.Random) -> list[SymptomLog]:
    """Create ~1-2 entries per day following the patient's severity curve, with noise."""
    logs: list[SymptomLog] = []
    for day in range(DAYS_OF_HISTORY, -1, -1):
        for _ in range(rng.choice((0, 1, 1, 2))):
            progress = 1 - day / DAYS_OF_HISTORY
            expected = patient.start_severity + (patient.end_severity - patient.start_severity) * (
                progress
            )
            severity = round(expected + rng.uniform(-1.2, 1.2))
            severity = max(SEVERITY_MIN, min(SEVERITY_MAX, severity))
            occurred = now - timedelta(
                days=day, hours=rng.randint(0, 12), minutes=rng.randint(0, 59)
            )
            logs.append(
                SymptomLog(
                    patient_id=patient.patient_id,
                    symptom=rng.choice(patient.symptoms),
                    severity=severity,
                    timestamp=min(occurred, now),
                )
            )
    return logs


def seed(session: Session, now: datetime | None = None) -> dict[str, int]:
    """Replace the demo patients' logs with fresh demo data. Returns rows per patient."""
    now = now or utc_now()
    rng = random.Random(RANDOM_SEED)  # noqa: S311 - demo data, not security-sensitive
    counts: dict[str, int] = {}
    for patient in DEMO_PATIENTS:
        session.execute(delete(SymptomLog).where(SymptomLog.patient_id == patient.patient_id))
        logs = build_logs(patient, now, rng)
        session.add_all(logs)
        counts[patient.patient_id] = len(logs)
    session.commit()
    return counts


def main() -> None:
    init_db(engine)
    with SessionLocal() as session:
        counts = seed(session)
    for patient_id, count in counts.items():
        print(f"Seeded {count} entries for {patient_id}")
    print(f"Database: {get_settings().database_url}")


if __name__ == "__main__":
    main()
