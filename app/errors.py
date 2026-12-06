"""Consistent error envelope and exception handlers.

Every error leaves the API as::

    {"error": {"code": "...", "message": "...", "details": [{"field": ..., "message": ...}]}}

so the front end only has to understand one shape.
"""

import logging
from collections.abc import Sequence
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.schemas import (
    FIELD_ERROR_MESSAGES,
    FIELD_LABELS,
    RULE_ERROR_TYPE,
    ErrorBody,
    ErrorDetail,
    ErrorResponse,
)
from app.security import apply_security_headers

logger = logging.getLogger("healthtrack")

_LOCATION_PREFIXES = {"body", "query", "path", "header", "cookie"}


def error_response(
    status_code: int,
    code: str,
    message: str,
    details: Sequence[ErrorDetail] = (),
) -> JSONResponse:
    """Build a JSONResponse using the shared error envelope."""
    body = ErrorResponse(error=ErrorBody(code=code, message=message, details=list(details)))
    return JSONResponse(status_code=status_code, content=body.model_dump(mode="json"))


def _field_name(loc: Sequence[Any]) -> str:
    """Turn a Pydantic location like ('body', 'severity') into 'severity'."""
    parts = [str(part) for part in loc if part not in _LOCATION_PREFIXES]
    return ".".join(parts) if parts else "body"


def _friendly_message(field: str, error: dict[str, Any]) -> str:
    """Map a raw Pydantic error to a short, user-facing sentence."""
    error_type = error.get("type", "")
    if error_type == "json_invalid":
        return "Request body is not valid JSON"
    if error_type == RULE_ERROR_TYPE:
        return str(error["msg"])
    if field == "body":
        if error_type == "missing":
            return "Request body is required"
        return "Request body must be a JSON object"
    if error_type == "extra_forbidden":
        return f"Unknown field '{field}' is not allowed"
    if error_type == "missing" or (error.get("input") is None and error_type.endswith("_type")):
        return f"{FIELD_LABELS.get(field, field)} is required"
    return FIELD_ERROR_MESSAGES.get(field, str(error.get("msg", "Invalid value")))


def _validation_details(errors: Sequence[dict[str, Any]]) -> list[ErrorDetail]:
    details: list[ErrorDetail] = []
    for error in errors:
        loc = error.get("loc", ())
        # Malformed JSON reports a character offset as its location; it is not a field.
        field = "body" if error.get("type") == "json_invalid" else _field_name(loc)
        details.append(ErrorDetail(field=field, message=_friendly_message(field, error)))
    return details


async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    return error_response(
        422,
        "validation_error",
        "The request contains invalid data",
        _validation_details(exc.errors()),
    )


async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    if exc.status_code == 404:
        return error_response(404, "not_found", "The requested resource was not found")
    response = error_response(exc.status_code, "http_error", str(exc.detail))
    if exc.headers:
        response.headers.update(exc.headers)
    return response


async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    """Log the full traceback server-side but return only a generic message."""
    logger.exception("Unhandled error while processing %s %s", request.method, request.url.path)
    response = error_response(
        500, "internal_error", "Something went wrong on our side. Please try again later."
    )
    # Starlette renders 500s outside the normal middleware stack, so add headers here.
    apply_security_headers(request, response)
    return response


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, handle_validation_error)  # type: ignore[arg-type]
    app.add_exception_handler(StarletteHTTPException, handle_http_exception)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, handle_unexpected_error)
