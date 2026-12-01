from typing import Any

from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from smarthire.common.errors import ErrorCode
from smarthire.common.request_id import current_request_id


class ErrorBody(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)

    code: ErrorCode
    message: str
    request_id: str | None = None
    details: dict[str, list[str]] | None = Field(
        default=None,
        description="Field name mapped to the validation messages for that field",
    )


class ErrorEnvelope(BaseModel):
    error: ErrorBody


ERROR_DESCRIPTIONS: dict[int, str] = {
    400: "Malformed request (for example invalid JSON)",
    401: "Missing, invalid or expired access token",
    403: "Authenticated, but not allowed to perform this action",
    404: "Resource not found",
    409: "Conflicts with existing data or the current state of the resource",
    413: "Request body too large",
    422: "Validation failed for the body, a query parameter or a path parameter",
    503: "A dependency needed to complete the request is unavailable; retry later",
}


def documented_errors(*status_codes: int) -> dict[int | str, dict[str, Any]]:
    return {
        status_code: {"model": ErrorEnvelope, "description": ERROR_DESCRIPTIONS[status_code]}
        for status_code in status_codes
    }


def build_error_response(
    status_code: int,
    code: ErrorCode,
    message: str,
    details: dict[str, list[str]] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    envelope = ErrorEnvelope(
        error=ErrorBody(
            code=code,
            message=message,
            request_id=current_request_id.get(),
            details=details,
        )
    )
    return JSONResponse(
        status_code=status_code,
        content=envelope.model_dump(mode="json", by_alias=True, exclude_none=True),
        headers=headers,
    )
