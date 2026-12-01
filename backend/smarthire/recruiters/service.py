import uuid
from typing import Annotated

from fastapi import Depends
from sqlalchemy import ColumnElement, delete, exists, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from smarthire.accounts.models import UserAccount, UserRole
from smarthire.accounts.service import build_new_account
from smarthire.common.database_errors import is_foreign_key_violation
from smarthire.common.errors import ConflictError, NotFoundError
from smarthire.common.pagination import PageRequest
from smarthire.common.value_types import LIKE_ESCAPE_CHARACTER, contains_pattern
from smarthire.database import DatabaseSession
from smarthire.jobs.models import Job
from smarthire.recruiters.models import Recruiter
from smarthire.recruiters.schemas import (
    RecruiterListFilters,
    RecruiterRegistration,
    RecruiterUpdate,
)


def recruiter_not_found(recruiter_id: uuid.UUID) -> NotFoundError:
    return NotFoundError(f"Recruiter {recruiter_id} not found")


def recruiter_filter_conditions(filters: RecruiterListFilters) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = []
    if filters.name:
        conditions.append(
            Recruiter.full_name.ilike(contains_pattern(filters.name), escape=LIKE_ESCAPE_CHARACTER)
        )
    if filters.company_name:
        conditions.append(
            Recruiter.company_name.ilike(
                contains_pattern(filters.company_name), escape=LIKE_ESCAPE_CHARACTER
            )
        )
    return conditions


class RecruiterService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def register(self, registration: RecruiterRegistration) -> Recruiter:
        account = await build_new_account(
            self._session, registration.email, registration.password, UserRole.RECRUITER
        )
        recruiter = Recruiter(
            account=account,
            full_name=registration.full_name,
            company_name=registration.company_name,
        )
        self._session.add(recruiter)
        await self._session.commit()
        return await self.get_by_id(recruiter.id)

    async def list(
        self, filters: RecruiterListFilters, page: PageRequest
    ) -> tuple[list[Recruiter], int]:
        conditions = recruiter_filter_conditions(filters)
        total = await self._session.scalar(
            select(func.count()).select_from(Recruiter).where(*conditions)
        )
        recruiters = await self._session.scalars(
            select(Recruiter)
            .where(*conditions)
            .order_by(Recruiter.created_at.desc(), Recruiter.id.desc())
            .limit(page.limit)
            .offset(page.offset)
        )
        return list(recruiters), total or 0

    async def get_by_id(self, recruiter_id: uuid.UUID) -> Recruiter:
        recruiter = await self._session.scalar(
            select(Recruiter)
            .where(Recruiter.id == recruiter_id)
            .execution_options(populate_existing=True)
        )
        if recruiter is None:
            raise recruiter_not_found(recruiter_id)
        return recruiter

    async def update(self, recruiter_id: uuid.UUID, changes: RecruiterUpdate) -> Recruiter:
        recruiter = await self.get_by_id(recruiter_id)
        for field_name, value in changes.model_dump(exclude_unset=True).items():
            setattr(recruiter, field_name, value)
        await self._session.commit()
        return await self.get_by_id(recruiter_id)

    async def delete_by_id(self, recruiter_id: uuid.UUID) -> None:
        still_owns_jobs = await self._session.scalar(
            select(exists().where(Job.recruiter_id == recruiter_id))
        )
        if still_owns_jobs:
            raise self._still_owns_jobs(recruiter_id)
        try:
            deleted_account_id = await self._session.scalar(
                delete(UserAccount)
                .where(UserAccount.id == recruiter_id, UserAccount.role == UserRole.RECRUITER)
                .returning(UserAccount.id)
            )
            await self._session.commit()
        except IntegrityError as error:
            await self._session.rollback()
            if is_foreign_key_violation(error):
                raise self._still_owns_jobs(recruiter_id) from error
            raise
        if deleted_account_id is None:
            raise recruiter_not_found(recruiter_id)

    @staticmethod
    def _still_owns_jobs(recruiter_id: uuid.UUID) -> ConflictError:
        return ConflictError(
            f"Recruiter {recruiter_id} still owns jobs; "
            "delete those jobs before deleting the recruiter"
        )


def get_recruiter_service(session: DatabaseSession) -> RecruiterService:
    return RecruiterService(session)


RecruiterServiceDependency = Annotated[RecruiterService, Depends(get_recruiter_service)]
