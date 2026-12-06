"""Application factory: wires routers, exception handlers and startup."""

import mimetypes
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import RequestResponseEndpoint

from app.api import health, symptoms
from app.database import init_db
from app.errors import register_exception_handlers
from app.security import apply_security_headers

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

# Some Windows registries map .js to text/plain; with `nosniff` the browser
# would then refuse to run our ES modules, so register the correct type.
mimetypes.add_type("text/javascript", ".js")


def create_app(*, create_tables: bool = True) -> FastAPI:
    """Build the FastAPI application.

    `create_tables=False` lets tests skip touching the default database; they
    provide their own isolated database through a dependency override.
    """

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        if create_tables:
            init_db()
        yield

    app = FastAPI(
        title="HealthTrack API",
        version="0.1.0",
        description="Log patient symptoms and review severity trends over time.",
        lifespan=lifespan,
        redoc_url=None,  # Swagger UI at /docs is enough; one docs UI = one CSP exception.
    )
    register_exception_handlers(app)

    @app.middleware("http")
    async def security_headers(request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        apply_security_headers(request, response)
        return response

    app.include_router(health.router)
    app.include_router(symptoms.router)

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    return app


app = create_app()
