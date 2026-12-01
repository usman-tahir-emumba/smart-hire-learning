from sqlalchemy.exc import DBAPIError

UNIQUE_VIOLATION = "23505"
FOREIGN_KEY_VIOLATION = "23503"


def postgres_error_code(error: DBAPIError) -> str | None:
    driver_error = error.orig
    code = getattr(driver_error, "sqlstate", None) or getattr(driver_error, "pgcode", None)
    return str(code) if code else None


def is_unique_violation(error: DBAPIError) -> bool:
    return postgres_error_code(error) == UNIQUE_VIOLATION


def is_foreign_key_violation(error: DBAPIError) -> bool:
    return postgres_error_code(error) == FOREIGN_KEY_VIOLATION
