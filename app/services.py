"""Business logic that sits between the HTTP layer and the repository.

The trend maths is written as small pure functions so it can be unit-tested
without a database or HTTP.
"""

from collections import Counter
from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Final

from sqlalchemy.orm import Session

from app import repository
from app.models import SymptomLog
from app.schemas import (
    SortOrder,
    SymptomHistory,
    SymptomLogCreate,
    SymptomLogRead,
    SymptomSummary,
    Trend,
)
from app.timeutils import utc_now

TREND_WINDOW: Final = timedelta(days=14)
MIN_TREND_POINTS: Final = 3
# Slopes smaller than this (severity points per day) count as "stable":
# 0.1/day is roughly a 1.4-point change across the two-week window.
STABLE_SLOPE_PER_DAY: Final = 0.1

SECONDS_PER_DAY: Final = 86_400

SeverityPoint = tuple[datetime, int]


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


def severity_slope_per_day(points: Sequence[SeverityPoint]) -> float | None:
    """Least-squares slope of severity against time, in severity points per day.

    Returns None when a slope is undefined: fewer than two points, or all
    points at the same instant (zero variance in x).
    """
    if len(points) < 2:
        return None
    origin = points[0][0]
    xs = [(when - origin).total_seconds() / SECONDS_PER_DAY for when, _ in points]
    ys = [float(severity) for _, severity in points]
    mean_x = sum(xs) / len(xs)
    mean_y = sum(ys) / len(ys)
    variance_x = sum((x - mean_x) ** 2 for x in xs)
    if variance_x == 0:
        return None
    covariance = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=True))
    return covariance / variance_x


def classify_trend(points: Sequence[SeverityPoint], now: datetime) -> Trend:
    """Classify severity over the last TREND_WINDOW as improving/worsening/stable.

    Rising severity means the patient is getting worse, so a positive slope is
    "worsening" and a negative one "improving".
    """
    window_start = now - TREND_WINDOW
    recent = [point for point in points if point[0] >= window_start]
    if len(recent) < MIN_TREND_POINTS:
        return "insufficient_data"
    slope = severity_slope_per_day(recent)
    if slope is None:
        return "insufficient_data"
    if abs(slope) < STABLE_SLOPE_PER_DAY:
        return "stable"
    return "worsening" if slope > 0 else "improving"


def _normalise_symptom(text: str) -> str:
    return " ".join(text.casefold().split())


def most_common_symptom(logs: Sequence[SymptomLog]) -> str | None:
    """Most frequent symptom, ignoring case and extra whitespace.

    `logs` must be in chronological order. Ties go to the symptom seen most
    recently, and the most recent spelling is the one returned.
    """
    if not logs:
        return None
    counts = Counter(_normalise_symptom(log.symptom) for log in logs)
    last_seen: dict[str, int] = {}
    latest_spelling: dict[str, str] = {}
    for position, log in enumerate(logs):
        key = _normalise_symptom(log.symptom)
        last_seen[key] = position
        latest_spelling[key] = log.symptom
    winner = max(counts, key=lambda key: (counts[key], last_seen[key]))
    return latest_spelling[winner]


def get_patient_summary(
    session: Session, patient_id: str, now: datetime | None = None
) -> SymptomSummary:
    """Compute provider insights for a patient from their full history."""
    logs = repository.list_by_patient(session, patient_id, order="asc")
    if not logs:
        return SymptomSummary(
            patient_id=patient_id,
            count=0,
            average_severity=None,
            max_severity=None,
            latest_entry=None,
            most_common_symptom=None,
            trend="insufficient_data",
        )
    severities = [log.severity for log in logs]
    return SymptomSummary(
        patient_id=patient_id,
        count=len(logs),
        average_severity=round(sum(severities) / len(severities), 1),
        max_severity=max(severities),
        latest_entry=SymptomLogRead.model_validate(logs[-1]),
        most_common_symptom=most_common_symptom(logs),
        trend=classify_trend([(log.timestamp, log.severity) for log in logs], now or utc_now()),
    )
