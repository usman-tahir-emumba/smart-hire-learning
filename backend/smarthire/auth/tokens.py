import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt

from smarthire.accounts.models import UserRole
from smarthire.common.errors import UnauthorizedError
from smarthire.config import Settings

ACCESS_TOKEN_ALGORITHM = "HS256"
REQUIRED_CLAIMS = ["sub", "role", "iat", "exp"]


@dataclass(frozen=True)
class AccessTokenClaims:
    account_id: uuid.UUID
    role: UserRole


@dataclass(frozen=True)
class IssuedAccessToken:
    token: str
    expires_in_seconds: int


def issue_access_token(
    account_id: uuid.UUID, role: UserRole, settings: Settings
) -> IssuedAccessToken:
    issued_at = datetime.now(tz=UTC)
    lifetime = timedelta(minutes=settings.access_token_expire_minutes)
    token = jwt.encode(
        {
            "sub": str(account_id),
            "role": role.value,
            "iat": issued_at,
            "exp": issued_at + lifetime,
        },
        settings.jwt_secret_key,
        algorithm=ACCESS_TOKEN_ALGORITHM,
    )
    return IssuedAccessToken(token=token, expires_in_seconds=int(lifetime.total_seconds()))


def decode_access_token(token: str, settings: Settings) -> AccessTokenClaims:
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[ACCESS_TOKEN_ALGORITHM],
            options={"require": REQUIRED_CLAIMS},
        )
        return AccessTokenClaims(
            account_id=uuid.UUID(str(claims["sub"])), role=UserRole(claims["role"])
        )
    except jwt.ExpiredSignatureError as error:
        raise UnauthorizedError("Access token has expired") from error
    except (jwt.PyJWTError, ValueError) as error:
        raise UnauthorizedError("Access token is invalid") from error
