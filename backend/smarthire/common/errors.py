from enum import StrEnum


class ErrorCode(StrEnum):
    BAD_REQUEST = "BAD_REQUEST"
    MALFORMED_JSON = "MALFORMED_JSON"
    UNAUTHORIZED = "UNAUTHORIZED"
    FORBIDDEN = "FORBIDDEN"
    NOT_FOUND = "NOT_FOUND"
    METHOD_NOT_ALLOWED = "METHOD_NOT_ALLOWED"
    CONFLICT = "CONFLICT"
    CONFLICT_STATE = "CONFLICT_STATE"
    PAYLOAD_TOO_LARGE = "PAYLOAD_TOO_LARGE"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    DUPLICATE_APPLICATION = "DUPLICATE_APPLICATION"
    NOT_ELIGIBLE = "NOT_ELIGIBLE"
    APPLICATION_LIMIT_REACHED = "APPLICATION_LIMIT_REACHED"
    IDEMPOTENCY_KEY_REUSED = "IDEMPOTENCY_KEY_REUSED"
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class DomainError(Exception):
    status_code = 400
    code = ErrorCode.BAD_REQUEST

    def __init__(
        self,
        message: str,
        details: dict[str, list[str]] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.details = details
        self.headers = headers


class UnauthorizedError(DomainError):
    status_code = 401
    code = ErrorCode.UNAUTHORIZED

    def __init__(self, message: str) -> None:
        super().__init__(message, headers={"WWW-Authenticate": "Bearer"})


class ForbiddenError(DomainError):
    status_code = 403
    code = ErrorCode.FORBIDDEN


class NotFoundError(DomainError):
    status_code = 404
    code = ErrorCode.NOT_FOUND


class ConflictError(DomainError):
    status_code = 409
    code = ErrorCode.CONFLICT


class InvalidStateTransitionError(DomainError):
    status_code = 409
    code = ErrorCode.CONFLICT_STATE


class PayloadTooLargeError(DomainError):
    status_code = 413
    code = ErrorCode.PAYLOAD_TOO_LARGE


class DuplicateApplicationError(DomainError):
    status_code = 409
    code = ErrorCode.DUPLICATE_APPLICATION


class NotEligibleError(DomainError):
    status_code = 422
    code = ErrorCode.NOT_ELIGIBLE


class ApplicationLimitReachedError(DomainError):
    status_code = 409
    code = ErrorCode.APPLICATION_LIMIT_REACHED


class IdempotencyKeyReusedError(DomainError):
    status_code = 422
    code = ErrorCode.IDEMPOTENCY_KEY_REUSED


class ServiceUnavailableError(DomainError):
    status_code = 503
    code = ErrorCode.SERVICE_UNAVAILABLE
