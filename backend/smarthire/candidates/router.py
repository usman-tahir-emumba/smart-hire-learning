import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from pydantic import BeforeValidator, NonNegativeInt

from smarthire.auth.dependencies import (
    AuthenticatedAccount,
    CurrentAccount,
    CurrentRecruiter,
    ensure_acting_on_own_profile,
)
from smarthire.candidates.schemas import (
    CandidateListFilters,
    CandidateRead,
    CandidateRegistration,
    CandidateUpdate,
)
from smarthire.candidates.service import CandidateServiceDependency
from smarthire.common.error_envelope import documented_errors
from smarthire.common.errors import ForbiddenError
from smarthire.common.pagination import Page, PageRequestQuery
from smarthire.common.value_types import OptionalSearchText, empty_query_value_as_none

router = APIRouter(prefix="/candidates", tags=["candidates"])


def read_candidate_list_filters(
    skill: Annotated[OptionalSearchText, Query()] = None,
    name: Annotated[OptionalSearchText, Query()] = None,
    min_experience: Annotated[
        NonNegativeInt | None,
        BeforeValidator(empty_query_value_as_none),
        Query(alias="minExperience"),
    ] = None,
) -> CandidateListFilters:
    return CandidateListFilters(skill=skill, name=name, min_experience=min_experience)


def ensure_may_view_candidate(account: AuthenticatedAccount, candidate_id: uuid.UUID) -> None:
    if not account.is_recruiter and account.id != candidate_id:
        raise ForbiddenError("Candidates can only view their own profile")


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    summary="Register a candidate account and profile",
    responses=documented_errors(400, 409, 422),
)
async def register_candidate(
    registration: CandidateRegistration, candidates: CandidateServiceDependency
) -> CandidateRead:
    return CandidateRead.model_validate(await candidates.register(registration))


@router.get(
    "",
    summary="Search candidates (recruiters only)",
    responses=documented_errors(401, 403, 422),
)
async def list_candidates(
    _recruiter: CurrentRecruiter,
    filters: Annotated[CandidateListFilters, Depends(read_candidate_list_filters)],
    page: PageRequestQuery,
    candidates: CandidateServiceDependency,
) -> Page[CandidateRead]:
    items, total = await candidates.list(filters, page)
    return Page[CandidateRead](
        items=[CandidateRead.model_validate(item) for item in items],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


@router.get(
    "/{candidate_id}",
    summary="Get a candidate (recruiters, or the candidate themselves)",
    responses=documented_errors(401, 403, 404, 422),
)
async def get_candidate(
    candidate_id: uuid.UUID, account: CurrentAccount, candidates: CandidateServiceDependency
) -> CandidateRead:
    ensure_may_view_candidate(account, candidate_id)
    return CandidateRead.model_validate(await candidates.get_by_id(candidate_id))


@router.patch(
    "/{candidate_id}",
    summary="Update your own candidate profile (email cannot change)",
    responses=documented_errors(400, 401, 403, 404, 422),
)
async def update_candidate(
    candidate_id: uuid.UUID,
    changes: CandidateUpdate,
    account: CurrentAccount,
    candidates: CandidateServiceDependency,
) -> CandidateRead:
    ensure_acting_on_own_profile(account, candidate_id)
    return CandidateRead.model_validate(await candidates.update(candidate_id, changes))


@router.delete(
    "/{candidate_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete your own candidate account",
    responses=documented_errors(401, 403, 404, 422),
)
async def delete_candidate(
    candidate_id: uuid.UUID, account: CurrentAccount, candidates: CandidateServiceDependency
) -> None:
    ensure_acting_on_own_profile(account, candidate_id)
    await candidates.delete_by_id(candidate_id)
