"""Validation edge cases for POST /api/symptoms and the consistent error shape."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.constants import MAX_SYMPTOM_LENGTH
from tests.helpers import assert_validation_error, post_symptom


@pytest.mark.parametrize(
    "symptom",
    [
        pytest.param("", id="empty"),
        pytest.param("   ", id="whitespace-only"),
        pytest.param("\n\t ", id="whitespace-control-chars"),
        pytest.param(..., id="missing"),
        pytest.param(None, id="null"),
        pytest.param("x" * (MAX_SYMPTOM_LENGTH + 1), id="501-chars"),
        pytest.param(123, id="number"),
        pytest.param(["Headache"], id="list"),
    ],
)
def test_invalid_symptom_is_rejected(client: TestClient, symptom: Any) -> None:
    assert_validation_error(post_symptom(client, symptom=symptom), "symptom")


@pytest.mark.parametrize(
    "severity",
    [
        pytest.param(0, id="zero"),
        pytest.param(11, id="eleven"),
        pytest.param(-3, id="negative"),
        pytest.param(5.5, id="float"),
        pytest.param(5.0, id="integral-float"),
        pytest.param("5", id="numeric-string"),
        pytest.param(True, id="true"),
        pytest.param(False, id="false"),
        pytest.param(None, id="null"),
        pytest.param(..., id="missing"),
    ],
)
def test_invalid_severity_is_rejected(client: TestClient, severity: Any) -> None:
    error = assert_validation_error(post_symptom(client, severity=severity), "severity")
    messages = {d["field"]: d["message"] for d in error["details"]}
    if severity not in (None, ...):
        assert messages["severity"] == "Severity must be an integer between 1 and 10"


@pytest.mark.parametrize(
    "patient_id",
    [
        pytest.param("", id="empty"),
        pytest.param("   ", id="whitespace-only"),
        pytest.param("x" * 65, id="too-long"),
        pytest.param("../x", id="path-traversal"),
        pytest.param("a b", id="inner-space"),
        pytest.param("<x>", id="html"),
        pytest.param("p1;DROP TABLE symptom_logs", id="sql-ish"),
        pytest.param(42, id="number"),
        pytest.param(None, id="null"),
        pytest.param(..., id="missing"),
    ],
)
def test_invalid_patient_id_is_rejected(client: TestClient, patient_id: Any) -> None:
    assert_validation_error(post_symptom(client, patient_id=patient_id), "patient_id")


@pytest.mark.parametrize(
    "timestamp",
    [
        pytest.param((datetime.now(UTC) + timedelta(days=1)).isoformat(), id="tomorrow"),
        pytest.param("2999-01-01T00:00:00Z", id="far-future"),
        pytest.param("1899-12-31T23:59:59Z", id="before-1900"),
        pytest.param("not-a-date", id="garbage"),
        pytest.param("2026-13-45T25:61:00Z", id="impossible-date"),
        pytest.param(1767225600, id="unix-epoch-number"),
        pytest.param(True, id="boolean"),
    ],
)
def test_invalid_timestamp_is_rejected(client: TestClient, timestamp: Any) -> None:
    assert_validation_error(post_symptom(client, timestamp=timestamp), "timestamp")


def test_future_timestamp_has_clear_message(client: TestClient) -> None:
    error = assert_validation_error(
        post_symptom(client, timestamp="2999-01-01T00:00:00Z"), "timestamp"
    )
    assert error["details"][0]["message"] == "Timestamp cannot be in the future"


@pytest.mark.parametrize("severity", [1, 10])
def test_boundary_severity_values_are_accepted(client: TestClient, severity: int) -> None:
    response = post_symptom(client, severity=severity)
    assert response.status_code == 201
    assert response.json()["severity"] == severity


def test_symptom_of_exactly_max_length_is_accepted(client: TestClient) -> None:
    symptom = "x" * MAX_SYMPTOM_LENGTH
    response = post_symptom(client, symptom=symptom)
    assert response.status_code == 201
    assert response.json()["symptom"] == symptom


def test_patient_id_of_exactly_max_length_is_accepted(client: TestClient) -> None:
    response = post_symptom(client, patient_id="a" * 64)
    assert response.status_code == 201


def test_unknown_extra_field_is_rejected(client: TestClient) -> None:
    error = assert_validation_error(post_symptom(client, is_admin=True), "is_admin")
    assert error["details"][0]["message"] == "Unknown field 'is_admin' is not allowed"


def test_id_and_created_at_cannot_be_client_supplied(client: TestClient) -> None:
    assert_validation_error(post_symptom(client, id=999), "id")
    assert_validation_error(post_symptom(client, created_at="2026-01-01T00:00:00Z"), "created_at")


def test_malformed_json_body_returns_clean_422(client: TestClient) -> None:
    response = client.post(
        "/api/symptoms",
        content=b'{"patient_id": "p1", "symptom": ',
        headers={"Content-Type": "application/json"},
    )
    error = assert_validation_error(response, "body")
    assert error["details"][0]["message"] == "Request body is not valid JSON"


@pytest.mark.parametrize("body", [b"[]", b'"just a string"', b"42"])
def test_non_object_json_body_is_rejected(client: TestClient, body: bytes) -> None:
    response = client.post(
        "/api/symptoms", content=body, headers={"Content-Type": "application/json"}
    )
    assert_validation_error(response, "body")


def test_missing_body_is_rejected(client: TestClient) -> None:
    assert_validation_error(client.post("/api/symptoms"), "body")


def test_multiple_invalid_fields_are_all_reported(client: TestClient) -> None:
    response = client.post("/api/symptoms", json={"patient_id": "", "symptom": " ", "severity": 0})
    error = assert_validation_error(response, "severity")
    assert {d["field"] for d in error["details"]} == {"patient_id", "symptom", "severity"}


def test_missing_field_message_is_human_friendly(client: TestClient) -> None:
    error = assert_validation_error(post_symptom(client, severity=...), "severity")
    assert error["details"][0]["message"] == "Severity is required"
