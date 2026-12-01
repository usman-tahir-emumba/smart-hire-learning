from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from smarthire.accounts.models import UserAccount, UserRole
from smarthire.auth.passwords import hash_password
from smarthire.common.errors import ConflictError


async def is_email_registered(session: AsyncSession, email: str) -> bool:
    return bool(await session.scalar(select(exists().where(UserAccount.email == email))))


async def build_new_account(
    session: AsyncSession, email: str, password: str, role: UserRole
) -> UserAccount:
    if await is_email_registered(session, email):
        raise ConflictError("An account with this email already exists")
    password_hash = await run_in_threadpool(hash_password, password)
    return UserAccount(email=email, password_hash=password_hash, role=role)


async def find_account_by_email(session: AsyncSession, email: str) -> UserAccount | None:
    return await session.scalar(select(UserAccount).where(UserAccount.email == email))
