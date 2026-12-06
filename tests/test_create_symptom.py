"""POST /api/symptoms - happy paths and timestamp handling."""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from tests.helpers import parse_api_datetime, post_symptom


def test_valid_entry_returns_201_with_all_fields(client: TestClient) -> None:
    response = post_symptom(
        client,
        patient_id="patient-001",
        symptom="Sharp pain in lower back",
        severity=7,
        timestamp="2026-02-01T09:15:00Z",
    )

    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"id", "patient_id", "symptom", "severity", "timestamp", "created_at"}
    assert isinstance(body["id"], int)
    assert body["patient_id"] == "patient-001"
    assert body["symptom"] == "Sharp pain in lower back"
    assert body["severity"] == 7
    assert parse_api_datetime(body["timestamp"]) == datetime(2026, 2, 1, 9, 15, tzinfo=UTC)
    assert parse_api_datetime(body["created_at"]).tzinfo is not None


def test_omitted_timestamp_defaults_to_now_utc(client: TestClient) -> None:
    before = datetime.now(UTC)
    response = post_symptom(client)
    after = datetime.now(UTC)

    assert response.status_code == 201
    timestamp = parse_api_datetime(response.json()["timestamp"])
    assert timestamp.utcoffset() == timedelta(0)
    assert before - timedelta(seconds=1) <= timestamp <= after + timedelta(seconds=1)


def test_null_timestamp_is_treated_as_omitted(client: TestClient) -> None:
    response = post_symptom(client, timestamp=None)
    assert response.status_code == 201


def test_naive_timestamp_is_treated_as_utc(client: TestClient) -> None:
    response = post_symptom(client, timestamp="2026-02-01T09:15:00")

    assert response.status_code == 201
    assert parse_api_datetime(response.json()["timestamp"]) == datetime(
        2026, 2, 1, 9, 15, tzinfo=UTC
    )


def test_offset_timestamp_is_normalised_to_utc(client: TestClient) -> None:
    response = post_symptom(client, timestamp="2026-02-01T14:30:00+05:30")

    assert response.status_code == 201
    raw = response.json()["timestamp"]
    assert raw.endswith(("Z", "+00:00"))
    assert parse_api_datetime(raw) == datetime(2026, 2, 1, 9, 0, tzinfo=UTC)


def test_timestamp_slightly_in_future_is_tolerated_for_clock_skew(client: TestClient) -> None:
    near_future = datetime.now(UTC) + timedelta(minutes=2)
    response = post_symptom(client, timestamp=near_future.isoformat())
    assert response.status_code == 201


def test_symptom_and_patient_id_whitespace_is_trimmed(client: TestClient) -> None:
    response = post_symptom(client, patient_id="  p1 ", symptom="   Nausea after meals \n")

    assert response.status_code == 201
    assert response.json()["symptom"] == "Nausea after meals"
    assert response.json()["patient_id"] == "p1"


def test_html_in_symptom_is_stored_and_returned_verbatim(client: TestClient) -> None:
    """The API stores user text as data; escaping is the renderer's job (UI uses textContent)."""
    payload = "<script>alert(1)</script>"
    response = post_symptom(client, symptom=payload)

    assert response.status_code == 201
    assert response.json()["symptom"] == payload
    assert response.headers["content-type"].startswith("application/json")


def test_unicode_symptom_is_accepted(client: TestClient) -> None:
    response = post_symptom(client, symptom="Mal de tête, très fort 🤕")
    assert response.status_code == 201
    assert response.json()["symptom"] == "Mal de tête, très fort 🤕"
