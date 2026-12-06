"""Small helpers shared by the API tests."""

from datetime import datetime
from typing import Any

from fastapi.testclient import TestClient


def parse_api_datetime(value: str) -> datetime:
    """Parse a datetime string returned by the API (which may end in 'Z')."""
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def post_symptom(client: TestClient, **overrides: Any) -> Any:
    """POST a valid symptom, with any field overridden (or removed with ...)."""
    payload: dict[str, Any] = {"patient_id": "p1", "symptom": "Headache", "severity": 5}
    for key, value in overrides.items():
        if value is ...:
            payload.pop(key, None)
        else:
            payload[key] = value
    return client.post("/api/symptoms", json=payload)


def assert_validation_error(response: Any, field: str) -> dict[str, Any]:
    """Assert the consistent 422 error envelope and that `field` is reported."""
    assert response.status_code == 422, response.text
    body = response.json()
    assert set(body) == {"error"}
    error = body["error"]
    assert error["code"] == "validation_error"
    assert isinstance(error["message"], str) and error["message"]
    fields = [detail["field"] for detail in error["details"]]
    assert field in fields, f"expected {field!r} in {fields!r}"
    for detail in error["details"]:
        assert detail["message"]
        assert "Traceback" not in detail["message"]
    return error
