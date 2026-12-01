import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer

from smarthire.accounts.models import UserAccount, UserRole
from smarthire.auth.tokens import decode_access_token
from smarthire.common.errors import ForbiddenError, UnauthorizedError
from smarthire.config import get_settings
from smarthire.database import DatabaseSession

access_token_from_header = OAuth2PasswordBearer(tokenUrl="/auth/token", auto_error=False)


@dataclass(frozen=True)
class AuthenticatedAccount:
    id: uuid.UUID
    email: str
    role: UserRole

    @property
    def is_recruiter(self) -> bool:
        return self.role is UserRole.RECRUITER

    @property
    def is_candidate(self) -> bool:
        return self.role is UserRole.CANDIDATE


async def read_optional_account(
    access_token: Annotated[str | None, Depends(access_token_from_header)],
    session: DatabaseSession,
) -> AuthenticatedAccount | None:
    if access_token is None:
        return None
    claims = decode_access_token(access_token, get_settings())
    account = await session.get(UserAccount, claims.account_id)
    if account is None or account.role is not claims.role:
        raise UnauthorizedError("Access token no longer matches an existing account")
    return AuthenticatedAccount(id=account.id, email=account.email, role=account.role)


async def require_account(
    account: Annotated[AuthenticatedAccount | None, Depends(read_optional_account)],
) -> AuthenticatedAccount:
    if account is None:
        raise UnauthorizedError("Authentication required")
    return account


async def require_recruiter(
    account: Annotated[AuthenticatedAccount, Depends(require_account)],
) -> AuthenticatedAccount:
    if not account.is_recruiter:
        raise ForbiddenError("Only recruiters can perform this action")
    return account


async def require_candidate(
    account: Annotated[AuthenticatedAccount, Depends(require_account)],
) -> AuthenticatedAccount:
    if not account.is_candidate:
        raise ForbiddenError("Only candidates can perform this action")
    return account


OptionalAccount = Annotated[AuthenticatedAccount | None, Depends(read_optional_account)]
CurrentAccount = Annotated[AuthenticatedAccount, Depends(require_account)]
CurrentRecruiter = Annotated[AuthenticatedAccount, Depends(require_recruiter)]
CurrentCandidate = Annotated[AuthenticatedAccount, Depends(require_candidate)]


def ensure_acting_on_own_profile(account: AuthenticatedAccount, profile_id: uuid.UUID) -> None:
    if account.id != profile_id:
        raise ForbiddenError("You can only change your own profile")
