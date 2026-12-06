"""The demo seed script produces valid, idempotent data that tells a clear story."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import services
from app.models import SymptomLog
from app.timeutils import utc_now
from scripts.seed_demo_data import DEMO_PATIENTS, seed


def test_seed_inserts_data_for_each_demo_patient(db_session: Session) -> None:
    counts = seed(db_session)

    assert set(counts) == {p.patient_id for p in DEMO_PATIENTS}
    assert all(count >= 10 for count in counts.values())
    total = db_session.scalar(select(func.count()).select_from(SymptomLog))
    assert total == sum(counts.values())


def test_seed_is_idempotent_and_leaves_other_patients_alone(db_session: Session) -> None:
    db_session.add(
        SymptomLog(patient_id="someone-else", symptom="Cough", severity=3, timestamp=utc_now())
    )
    db_session.commit()

    first = seed(db_session)
    second = seed(db_session)

    assert first == second
    total = db_session.scalar(select(func.count()).select_from(SymptomLog))
    assert total == sum(second.values()) + 1


def test_seed_demo_trends_match_their_story(db_session: Session) -> None:
    seed(db_session)

    assert services.get_patient_summary(db_session, "patient-001").trend == "improving"
    assert services.get_patient_summary(db_session, "patient-002").trend == "worsening"
