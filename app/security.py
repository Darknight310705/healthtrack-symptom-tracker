"""HTTP security headers applied to every response.

The app's own pages get a strict Content-Security-Policy: scripts only from
this origin plus the exact, pinned Chart.js path on jsDelivr; no inline
scripts or styles. FastAPI's Swagger UI (/docs) needs inline bootstrapping
code and CDN assets, so those paths get a separate, slightly looser policy.
"""

from typing import Final

from fastapi import Request, Response

CHART_JS_SOURCE: Final = "https://cdn.jsdelivr.net/npm/chart.js@4.6.3/"
SWAGGER_UI_SOURCE: Final = "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/"
DOCS_PATHS: Final = frozenset({"/docs", "/docs/oauth2-redirect"})

CONTENT_SECURITY_POLICY: Final = "; ".join(
    [
        "default-src 'self'",
        f"script-src 'self' {CHART_JS_SOURCE}",
        "style-src 'self'",
        "img-src 'self' data:",
        "connect-src 'self'",
        "font-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ]
)

DOCS_CONTENT_SECURITY_POLICY: Final = "; ".join(
    [
        "default-src 'self'",
        f"script-src 'self' 'unsafe-inline' {SWAGGER_UI_SOURCE}",
        f"style-src 'self' 'unsafe-inline' {SWAGGER_UI_SOURCE}",
        "img-src 'self' data: https://fastapi.tiangolo.com",
        "connect-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "frame-ancestors 'none'",
    ]
)

STATIC_SECURITY_HEADERS: Final = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


def apply_security_headers(request: Request, response: Response) -> None:
    """Add security headers to `response` in place."""
    response.headers.update(STATIC_SECURITY_HEADERS)
    is_docs = request.url.path in DOCS_PATHS
    response.headers["Content-Security-Policy"] = (
        DOCS_CONTENT_SECURITY_POLICY if is_docs else CONTENT_SECURITY_POLICY
    )
    if request.url.path.startswith("/api/"):
        # Health data must not linger in browser or proxy caches.
        response.headers["Cache-Control"] = "no-store"
