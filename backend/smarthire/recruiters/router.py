import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from smarthire.auth.dependencies import CurrentAccount, ensure_acting_on_own_profile
from smarthire.common.error_envelope import documented_errors
from smarthire.common.pagination import Page, PageRequestQuery
from smarthire.common.value_types import OptionalSearchText
from smarthire.recruiters.schemas import (
    RecruiterListFilters,
    RecruiterRead,
    RecruiterRegistration,
    RecruiterUpdate,
)
from smarthire.recruiters.service import RecruiterServiceDependency

router = APIRouter(prefix="/recruiters", tags=["recruiters"])


def read_recruiter_list_filters(
    name: Annotated[OptionalSearchText, Query()] = None,
    company_name: Annotated[OptionalSearchText, Query(alias="companyName")] = None,
) -> RecruiterListFilters:
    return RecruiterListFilters(name=name, company_name=company_name)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    summary="Register a recruiter account",
    responses=documented_errors(400, 409, 422),
)
async def register_recruiter(
    registration: RecruiterRegistration, recruiters: RecruiterServiceDependency
) -> RecruiterRead:
    return RecruiterRead.model_validate(await recruiters.register(registration))


@router.get(
    "",
    summary="List and search recruiters",
    responses=documented_errors(401, 422),
)
async def list_recruiters(
    _account: CurrentAccount,
    filters: Annotated[RecruiterListFilters, Depends(read_recruiter_list_filters)],
    page: PageRequestQuery,
    recruiters: RecruiterServiceDependency,
) -> Page[RecruiterRead]:
    items, total = await recruiters.list(filters, page)
    return Page[RecruiterRead](
        items=[RecruiterRead.model_validate(item) for item in items],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


@router.get(
    "/{recruiter_id}",
    summary="Get a recruiter",
    responses=documented_errors(401, 404, 422),
)
async def get_recruiter(
    recruiter_id: uuid.UUID, _account: CurrentAccount, recruiters: RecruiterServiceDependency
) -> RecruiterRead:
    return RecruiterRead.model_validate(await recruiters.get_by_id(recruiter_id))


@router.patch(
    "/{recruiter_id}",
    summary="Update your own recruiter profile (email cannot change)",
    responses=documented_errors(400, 401, 403, 404, 422),
)
async def update_recruiter(
    recruiter_id: uuid.UUID,
    changes: RecruiterUpdate,
    account: CurrentAccount,
    recruiters: RecruiterServiceDependency,
) -> RecruiterRead:
    ensure_acting_on_own_profile(account, recruiter_id)
    return RecruiterRead.model_validate(await recruiters.update(recruiter_id, changes))


@router.delete(
    "/{recruiter_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete your own recruiter account (rejected while you still own jobs)",
    responses=documented_errors(401, 403, 404, 409, 422),
)
async def delete_recruiter(
    recruiter_id: uuid.UUID, account: CurrentAccount, recruiters: RecruiterServiceDependency
) -> None:
    ensure_acting_on_own_profile(account, recruiter_id)
    await recruiters.delete_by_id(recruiter_id)
