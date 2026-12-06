"""Summary/insights endpoint and the pure trend functions behind it."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.services import (
    MIN_TREND_POINTS,
    TREND_WINDOW,
    classify_trend,
    most_common_symptom,
    severity_slope_per_day,
)
from tests.helpers import assert_validation_error, post_symptom

NOW = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)


def days_ago(days: float, now: datetime = NOW) -> datetime:
    return now - timedelta(days=days)


# --- severity_slope_per_day -------------------------------------------------


def test_slope_of_perfect_line_is_exact() -> None:
    points = [(days_ago(4), 2), (days_ago(3), 3), (days_ago(2), 4), (days_ago(1), 5)]
    assert severity_slope_per_day(points) == pytest.approx(1.0)


def test_slope_is_negative_when_severity_falls() -> None:
    points = [(days_ago(2), 9), (days_ago(1), 6), (days_ago(0), 3)]
    assert severity_slope_per_day(points) == pytest.approx(-3.0)


def test_slope_is_zero_for_constant_severity() -> None:
    points = [(days_ago(3), 5), (days_ago(2), 5), (days_ago(1), 5)]
    assert severity_slope_per_day(points) == pytest.approx(0.0)


def test_slope_uses_real_time_spacing_not_index() -> None:
    # Unevenly spaced samples that all lie on a 1-point-per-day line.
    points = [(days_ago(4), 2), (days_ago(2), 4), (days_ago(1), 5), (days_ago(0), 6)]
    assert severity_slope_per_day(points) == pytest.approx(1.0)


@pytest.mark.parametrize(
    "points",
    [
        pytest.param([], id="no-points"),
        pytest.param([(NOW, 5)], id="one-point"),
        pytest.param([(NOW, 2), (NOW, 8), (NOW, 5)], id="same-instant"),
    ],
)
def test_slope_is_undefined_without_time_variance(points) -> None:
    assert severity_slope_per_day(points) is None


# --- classify_trend ---------------------------------------------------------


def test_trend_needs_minimum_points() -> None:
    points = [(days_ago(2), 2), (days_ago(1), 9)]
    assert len(points) < MIN_TREND_POINTS
    assert classify_trend(points, NOW) == "insufficient_data"


def test_trend_ignores_points_outside_window() -> None:
    old = days_ago(TREND_WINDOW.days + 1)
    points = [(old, 1), (old, 1), (days_ago(2), 8), (days_ago(1), 9)]
    assert classify_trend(points, NOW) == "insufficient_data"


@pytest.mark.parametrize(
    ("severities", "expected"),
    [
        pytest.param([8, 7, 5, 4, 2], "improving", id="falling"),
        pytest.param([2, 3, 5, 6, 8], "worsening", id="rising"),
        pytest.param([5, 5, 5, 5], "stable", id="flat"),
        pytest.param([5, 6, 5, 6, 5], "stable", id="noisy-flat"),
    ],
)
def test_trend_direction(severities: list[int], expected: str) -> None:
    points = [(days_ago(len(severities) - i), s) for i, s in enumerate(severities)]
    assert classify_trend(points, NOW) == expected


def test_trend_with_all_points_at_same_instant_is_insufficient() -> None:
    assert classify_trend([(NOW, 1), (NOW, 5), (NOW, 9)], NOW) == "insufficient_data"


def test_most_common_symptom_of_no_logs_is_none() -> None:
    assert most_common_symptom([]) is None


# --- GET /api/patients/{id}/summary -----------------------------------------


def summary(client: TestClient, patient_id: str = "p1"):
    return client.get(f"/api/patients/{patient_id}/summary")


def log(client: TestClient, severity: int, days: float, symptom: str = "Headache") -> None:
    when = datetime.now(UTC) - timedelta(days=days)
    response = post_symptom(client, severity=severity, symptom=symptom, timestamp=when.isoformat())
    assert response.status_code == 201


def test_summary_for_unknown_patient_is_empty(client: TestClient) -> None:
    response = summary(client, "nobody")

    assert response.status_code == 200
    assert response.json() == {
        "patient_id": "nobody",
        "count": 0,
        "average_severity": None,
        "max_severity": None,
        "latest_entry": None,
        "most_common_symptom": None,
        "trend": "insufficient_data",
    }


def test_summary_statistics(client: TestClient) -> None:
    log(client, 3, days=3, symptom="Cough")
    log(client, 4, days=2, symptom="Headache")
    log(client, 8, days=1, symptom="Headache")

    body = summary(client).json()

    assert body["count"] == 3
    assert body["average_severity"] == 5.0
    assert body["max_severity"] == 8
    assert body["latest_entry"]["severity"] == 8
    assert body["most_common_symptom"] == "Headache"


def test_average_is_rounded_to_one_decimal(client: TestClient) -> None:
    for severity, days in [(1, 3), (2, 2), (2, 1)]:
        log(client, severity, days)
    assert summary(client).json()["average_severity"] == 1.7


def test_latest_entry_is_by_occurrence_time_not_insert_order(client: TestClient) -> None:
    log(client, 7, days=1, symptom="newest")
    log(client, 2, days=5, symptom="older, logged later")
    assert summary(client).json()["latest_entry"]["symptom"] == "newest"


def test_most_common_symptom_is_case_and_whitespace_insensitive(client: TestClient) -> None:
    log(client, 3, days=5, symptom="Nausea")
    log(client, 3, days=4, symptom="Nausea")
    log(client, 3, days=3, symptom="headache")
    log(client, 3, days=2, symptom="HEADACHE")
    log(client, 3, days=1, symptom="Headache  ")  # trimmed by the API

    assert summary(client).json()["most_common_symptom"] == "Headache"


def test_most_common_symptom_tie_goes_to_most_recent(client: TestClient) -> None:
    log(client, 3, days=2, symptom="Cough")
    log(client, 3, days=1, symptom="Fever")
    assert summary(client).json()["most_common_symptom"] == "Fever"


def test_summary_trend_insufficient_with_fewer_than_three_points(client: TestClient) -> None:
    log(client, 2, days=2)
    log(client, 9, days=1)
    assert summary(client).json()["trend"] == "insufficient_data"


@pytest.mark.parametrize(
    ("severities", "expected"),
    [
        pytest.param([9, 7, 5, 3], "improving", id="improving"),
        pytest.param([2, 4, 6, 8], "worsening", id="worsening"),
        pytest.param([5, 5, 5], "stable", id="stable"),
    ],
)
def test_summary_trend(client: TestClient, severities: list[int], expected: str) -> None:
    for i, severity in enumerate(severities):
        log(client, severity, days=len(severities) - i)
    assert summary(client).json()["trend"] == expected


def test_summary_rejects_invalid_patient_id(client: TestClient) -> None:
    assert_validation_error(summary(client, "bad id"), "patient_id")
