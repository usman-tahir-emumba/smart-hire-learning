from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm

from smarthire.auth.dependencies import CurrentAccount
from smarthire.auth.schemas import AccessTokenResponse, AccountRead
from smarthire.auth.service import authenticate_with_password
from smarthire.auth.tokens import issue_access_token
from smarthire.common.error_envelope import documented_errors
from smarthire.config import get_settings
from smarthire.database import DatabaseSession

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/token",
    summary="Exchange email and password for a bearer access token",
    responses=documented_errors(401, 422),
)
async def issue_token(
    credentials: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: DatabaseSession,
) -> AccessTokenResponse:
    account = await authenticate_with_password(session, credentials.username, credentials.password)
    issued = issue_access_token(account.id, account.role, get_settings())
    return AccessTokenResponse(access_token=issued.token, expires_in=issued.expires_in_seconds)


@router.get(
    "/me",
    summary="Identify the account behind the access token",
    responses=documented_errors(401),
)
async def read_current_account(account: CurrentAccount) -> AccountRead:
    return AccountRead.model_validate(account)
