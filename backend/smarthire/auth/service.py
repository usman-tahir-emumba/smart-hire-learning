from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from smarthire.accounts.models import UserAccount
from smarthire.accounts.service import find_account_by_email
from smarthire.auth.passwords import spend_equivalent_verification_time, verify_password
from smarthire.common.errors import UnauthorizedError
from smarthire.common.value_types import normalize_email

INVALID_CREDENTIALS_MESSAGE = "Incorrect email or password"


async def authenticate_with_password(
    session: AsyncSession, email: str, password: str
) -> UserAccount:
    account = await find_account_by_email(session, normalize_email(email))
    if account is None:
        await run_in_threadpool(spend_equivalent_verification_time, password)
        raise UnauthorizedError(INVALID_CREDENTIALS_MESSAGE)
    if not await run_in_threadpool(verify_password, password, account.password_hash):
        raise UnauthorizedError(INVALID_CREDENTIALS_MESSAGE)
    return account
