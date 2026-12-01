import logging
from collections.abc import Sequence
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

from smarthire.common.database_errors import is_foreign_key_violation, is_unique_violation
from smarthire.common.error_envelope import build_error_response
from smarthire.common.errors import DomainError, ErrorCode

REQUEST_LOCATIONS = {"body", "query", "path", "header", "cookie"}

error_logger = logging.getLogger("smarthire.errors")


def field_key_for(location: Sequence[Any]) -> str:
    parts = [str(part) for part in location]
    if len(parts) > 1 and parts[0] in REQUEST_LOCATIONS:
        parts = parts[1:]
    return ".".join(parts) if parts else "request"


def group_validation_messages(errors: Sequence[Any]) -> dict[str, list[str]]:
    messages_by_field: dict[str, list[str]] = {}
    for error in errors:
        field_key = field_key_for(error.get("loc", ()))
        messages_by_field.setdefault(field_key, []).append(str(error.get("msg", "Invalid value")))
    return messages_by_field


async def handle_domain_error(_request: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, DomainError)
    return build_error_response(
        status_code=error.status_code,
        code=error.code,
        message=error.message,
        details=error.details,
        headers=error.headers,
    )


async def handle_request_validation_error(_request: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, RequestValidationError)
    errors = error.errors()
    if any(item.get("type") == "json_invalid" for item in errors):
        return build_error_response(
            status_code=400,
            code=ErrorCode.MALFORMED_JSON,
            message="Request body is not valid JSON",
        )
    return build_error_response(
        status_code=422,
        code=ErrorCode.VALIDATION_ERROR,
        message="Request validation failed",
        details=group_validation_messages(errors),
    )


async def handle_http_exception(_request: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, StarletteHTTPException)
    code_by_status = {
        404: ErrorCode.NOT_FOUND,
        405: ErrorCode.METHOD_NOT_ALLOWED,
        413: ErrorCode.PAYLOAD_TOO_LARGE,
    }
    code = code_by_status.get(error.status_code, ErrorCode.BAD_REQUEST)
    message = "Route not found" if error.status_code == 404 else str(error.detail)
    return build_error_response(
        status_code=error.status_code,
        code=code,
        message=message,
        headers=dict(error.headers) if error.headers else None,
    )


async def handle_integrity_error(_request: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, IntegrityError)
    if is_unique_violation(error):
        return build_error_response(
            status_code=409,
            code=ErrorCode.CONFLICT,
            message="A resource with the same unique value already exists",
        )
    if is_foreign_key_violation(error):
        return build_error_response(
            status_code=409,
            code=ErrorCode.CONFLICT,
            message="The operation conflicts with a related resource",
        )
    error_logger.exception("integrity error", exc_info=error)
    return build_error_response(
        status_code=500,
        code=ErrorCode.INTERNAL_ERROR,
        message="An unexpected error occurred",
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, handle_domain_error)
    app.add_exception_handler(RequestValidationError, handle_request_validation_error)
    app.add_exception_handler(StarletteHTTPException, handle_http_exception)
    app.add_exception_handler(IntegrityError, handle_integrity_error)
