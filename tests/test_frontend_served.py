"""The single-page front end is served by FastAPI from the same origin."""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


def test_index_page_is_served_as_html(client: TestClient) -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "<title>HealthTrack" in response.text
    assert 'id="symptom-form"' in response.text


def test_index_page_has_security_headers(client: TestClient) -> None:
    headers = client.get("/").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert headers["referrer-policy"] == "no-referrer"
    assert "script-src 'self'" in headers["content-security-policy"]


def test_index_page_has_no_inline_scripts_or_styles(client: TestClient) -> None:
    """The strict CSP forbids inline code, so the page must not rely on any."""
    html = client.get("/").text
    assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html)
    assert "<style" not in html
    assert " style=" not in html
    assert not re.search(r"\son[a-z]+=", html)  # no inline event handlers


@pytest.mark.parametrize(
    "path",
    ["/static/js/main.js", "/static/js/api.js", "/static/js/ui.js", "/static/js/validation.js"],
)
def test_javascript_modules_are_served_with_js_mime_type(client: TestClient, path: str) -> None:
    response = client.get(path)

    assert response.status_code == 200
    # Module scripts are refused by browsers (with nosniff) unless the type is JavaScript.
    assert "javascript" in response.headers["content-type"]


def test_stylesheet_is_served(client: TestClient) -> None:
    response = client.get("/static/styles.css")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/css")


def test_missing_static_file_returns_404_envelope(client: TestClient) -> None:
    response = client.get("/static/js/nope.js")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_ui_never_uses_inner_html(client: TestClient) -> None:
    """User text must be rendered with textContent to stay XSS-safe."""
    for module in ("main", "api", "ui", "validation", "chart"):
        source = client.get(f"/static/js/{module}.js").text
        assert not re.search(r"\.(inner|outer)HTML\s*=", source)
        assert "insertAdjacentHTML(" not in source
        assert "document.write(" not in source


def test_static_text_files_are_valid_utf8() -> None:
    """Guard against editors saving in a legacy code page (e.g. cp1252 on Windows)."""
    static_dir = Path(__file__).resolve().parent.parent / "static"
    for path in static_dir.rglob("*"):
        if path.suffix in {".html", ".css", ".js"}:
            path.read_bytes().decode("utf-8")  # raises UnicodeDecodeError if not UTF-8


def test_chart_js_is_pinned_with_integrity_and_allowed_by_csp(client: TestClient) -> None:
    source = client.get("/static/js/chart.js").text
    url = re.search(r'CHART_JS_URL = "([^"]+)"', source)
    assert url, "chart.js must declare the CDN URL"
    assert re.search(r"chart\.js@\d+\.\d+\.\d+/", url.group(1)), "version must be exact"
    assert 'CHART_JS_INTEGRITY = "sha384-' in source
    csp = client.get("/").headers["content-security-policy"]
    script_sources = next(d for d in csp.split(";") if d.strip().startswith("script-src")).split()
    assert any(
        url.group(1).startswith(src) for src in script_sources[1:] if src.startswith("https")
    )
