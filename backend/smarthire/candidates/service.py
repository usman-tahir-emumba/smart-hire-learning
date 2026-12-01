import uuid
from typing import Annotated

from fastapi import Depends
from sqlalchemy import ColumnElement, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from smarthire.accounts.models import UserAccount, UserRole
from smarthire.accounts.service import build_new_account
from smarthire.candidates.models import Candidate
from smarthire.candidates.schemas import (
    CandidateListFilters,
    CandidateRegistration,
    CandidateUpdate,
)
from smarthire.common.errors import NotFoundError
from smarthire.common.pagination import PageRequest
from smarthire.common.value_types import LIKE_ESCAPE_CHARACTER, contains_pattern, normalize_skill
from smarthire.database import DatabaseSession


def candidate_not_found(candidate_id: uuid.UUID) -> NotFoundError:
    return NotFoundError(f"Candidate {candidate_id} not found")


def candidate_filter_conditions(filters: CandidateListFilters) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = []
    if filters.skill:
        conditions.append(Candidate.skills.contains([normalize_skill(filters.skill)]))
    if filters.name:
        conditions.append(
            Candidate.full_name.ilike(contains_pattern(filters.name), escape=LIKE_ESCAPE_CHARACTER)
        )
    if filters.min_experience is not None:
        conditions.append(Candidate.experience_years >= filters.min_experience)
    return conditions


class CandidateService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def register(self, registration: CandidateRegistration) -> Candidate:
        account = await build_new_account(
            self._session, registration.email, registration.password, UserRole.CANDIDATE
        )
        candidate = Candidate(
            account=account,
            full_name=registration.full_name,
            phone=registration.phone,
            headline=registration.headline,
            experience_years=registration.experience_years,
            skills=registration.skills,
            resume_url=str(registration.resume_url) if registration.resume_url else None,
        )
        self._session.add(candidate)
        await self._session.commit()
        return await self.get_by_id(candidate.id)

    async def list(
        self, filters: CandidateListFilters, page: PageRequest
    ) -> tuple[list[Candidate], int]:
        conditions = candidate_filter_conditions(filters)
        total = await self._session.scalar(
            select(func.count()).select_from(Candidate).where(*conditions)
        )
        candidates = await self._session.scalars(
            select(Candidate)
            .where(*conditions)
            .order_by(Candidate.created_at.desc(), Candidate.id.desc())
            .limit(page.limit)
            .offset(page.offset)
        )
        return list(candidates), total or 0

    async def get_by_id(self, candidate_id: uuid.UUID) -> Candidate:
        candidate = await self._session.scalar(
            select(Candidate)
            .where(Candidate.id == candidate_id)
            .execution_options(populate_existing=True)
        )
        if candidate is None:
            raise candidate_not_found(candidate_id)
        return candidate

    async def update(self, candidate_id: uuid.UUID, changes: CandidateUpdate) -> Candidate:
        candidate = await self.get_by_id(candidate_id)
        for field_name, value in changes.model_dump(mode="json", exclude_unset=True).items():
            setattr(candidate, field_name, value)
        await self._session.commit()
        return await self.get_by_id(candidate_id)

    async def delete_by_id(self, candidate_id: uuid.UUID) -> None:
        deleted_account_id = await self._session.scalar(
            delete(UserAccount)
            .where(UserAccount.id == candidate_id, UserAccount.role == UserRole.CANDIDATE)
            .returning(UserAccount.id)
        )
        await self._session.commit()
        if deleted_account_id is None:
            raise candidate_not_found(candidate_id)


def get_candidate_service(session: DatabaseSession) -> CandidateService:
    return CandidateService(session)


CandidateServiceDependency = Annotated[CandidateService, Depends(get_candidate_service)]
