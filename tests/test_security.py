"""Security headers and the generic 500 error handler."""

import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.database import get_db
from app.security import CHART_JS_SOURCE

EXPECTED_HEADERS = {
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "no-referrer",
}


def assert_security_headers(response) -> None:
    for name, value in EXPECTED_HEADERS.items():
        assert response.headers[name] == value
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/health"),
        ("GET", "/api/patients/p1/symptoms"),
        ("GET", "/api/patients/bad%20id/symptoms"),  # 422
        ("GET", "/api/does-not-exist"),  # 404
        ("POST", "/api/symptoms"),  # 422 (no body)
    ],
)
def test_security_headers_on_api_responses(client: TestClient, method: str, path: str) -> None:
    response = client.request(method, path)
    assert_security_headers(response)
    assert response.headers["cache-control"] == "no-store"


def test_csp_allows_only_self_and_pinned_chart_js_for_scripts(client: TestClient) -> None:
    csp = client.get("/api/health").headers["content-security-policy"]
    directives = dict(d.strip().split(" ", 1) for d in csp.split(";"))

    assert directives["default-src"] == "'self'"
    assert directives["script-src"] == f"'self' {CHART_JS_SOURCE}"
    assert "unsafe-inline" not in csp
    assert "unsafe-eval" not in csp


def test_docs_still_work_with_their_own_policy(client: TestClient) -> None:
    response = client.get("/docs")

    assert response.status_code == 200
    assert "swagger-ui" in response.text
    assert_security_headers(response)
    assert client.get("/openapi.json").status_code == 200


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_unknown_route_uses_error_envelope(client: TestClient) -> None:
    response = client.get("/api/does-not-exist")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_wrong_method_uses_error_envelope(client: TestClient) -> None:
    response = client.delete("/api/symptoms")

    assert response.status_code == 405
    assert response.json()["error"]["code"] == "http_error"
    assert "allow" in response.headers


def test_unhandled_exception_returns_generic_500_without_leaking_details(
    app: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    def broken_db():
        raise RuntimeError("database password is hunter2")

    app.dependency_overrides[get_db] = broken_db
    with (
        TestClient(app, raise_server_exceptions=False) as client,
        caplog.at_level(logging.ERROR, logger="healthtrack"),
    ):
        response = client.get("/api/patients/p1/symptoms")

    assert response.status_code == 500
    body = response.json()
    assert body == {
        "error": {
            "code": "internal_error",
            "message": "Something went wrong on our side. Please try again later.",
            "details": [],
        }
    }
    assert "hunter2" not in response.text
    assert "Traceback" not in response.text
    assert_security_headers(response)
    # ...but the real cause is logged server-side for debugging.
    assert "hunter2" in caplog.text
