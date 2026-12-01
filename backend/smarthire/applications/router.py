import uuid
from typing import Annotated

from fastapi import APIRouter, Body, Depends, Header, Query, Response, status
from pydantic import BeforeValidator

from smarthire.applications.models import Application, ApplicationStatus
from smarthire.applications.schemas import (
    ApplicationListFilters,
    ApplicationRead,
    ApplicationRejection,
    ApplicationSubmission,
)
from smarthire.applications.service import ApplicationServiceDependency
from smarthire.auth.dependencies import CurrentAccount, CurrentCandidate, CurrentRecruiter
from smarthire.common.error_envelope import documented_errors
from smarthire.common.pagination import Page, PageRequestQuery
from smarthire.common.value_types import empty_query_value_as_none

router = APIRouter(prefix="/applications", tags=["applications"])

IDEMPOTENT_REPLAY_HEADER = "Idempotent-Replayed"
APPLICATION_CHANGE_ERRORS = documented_errors(401, 403, 404, 409, 422)

IdempotencyKeyHeader = Annotated[
    str | None,
    Header(
        alias="Idempotency-Key",
        min_length=1,
        max_length=255,
        description=(
            "Client-generated key that makes retries safe: repeating the request with the same "
            "key and body returns the original application instead of a duplicate error"
        ),
    ),
]


def read_application_list_filters(
    job_id: Annotated[
        uuid.UUID | None, BeforeValidator(empty_query_value_as_none), Query(alias="jobId")
    ] = None,
    status: Annotated[
        ApplicationStatus | None, BeforeValidator(empty_query_value_as_none), Query()
    ] = None,
) -> ApplicationListFilters:
    return ApplicationListFilters(job_id=job_id, status=status)


def to_application_read(application: Application) -> ApplicationRead:
    return ApplicationRead.model_validate(application)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    summary=(
        "Apply to a published job: enforces one application per job, experience eligibility "
        "and application limits"
    ),
    responses=documented_errors(400, 401, 403, 404, 409, 422),
)
async def submit_application(
    submission: ApplicationSubmission,
    candidate: CurrentCandidate,
    applications: ApplicationServiceDependency,
    response: Response,
    idempotency_key: IdempotencyKeyHeader = None,
) -> ApplicationRead:
    submitted = await applications.submit(candidate.id, submission, idempotency_key)
    if submitted.replayed:
        response.headers[IDEMPOTENT_REPLAY_HEADER] = "true"
    return to_application_read(submitted.application)


@router.get(
    "",
    summary=(
        "List applications: candidates see their own, recruiters see applications to their jobs"
    ),
    responses=documented_errors(401, 422),
)
async def list_applications(
    viewer: CurrentAccount,
    filters: Annotated[ApplicationListFilters, Depends(read_application_list_filters)],
    page: PageRequestQuery,
    applications: ApplicationServiceDependency,
) -> Page[ApplicationRead]:
    items, total = await applications.list_visible(viewer, filters, page)
    return Page[ApplicationRead](
        items=[to_application_read(item) for item in items],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


@router.get(
    "/{application_id}",
    summary="Get an application with its stage history (its candidate or the job's recruiter)",
    responses=documented_errors(401, 404, 422),
)
async def get_application(
    application_id: uuid.UUID,
    viewer: CurrentAccount,
    applications: ApplicationServiceDependency,
) -> ApplicationRead:
    return to_application_read(await applications.get_visible(application_id, viewer))


@router.post(
    "/{application_id}/advance",
    summary="Move an active application to the next hiring stage of your job",
    responses=APPLICATION_CHANGE_ERRORS,
)
async def advance_application(
    application_id: uuid.UUID,
    recruiter: CurrentRecruiter,
    applications: ApplicationServiceDependency,
) -> ApplicationRead:
    return to_application_read(await applications.advance(application_id, recruiter.id))


@router.post(
    "/{application_id}/hire",
    summary="Hire the candidate of an active application to your job",
    responses=APPLICATION_CHANGE_ERRORS,
)
async def hire_application(
    application_id: uuid.UUID,
    recruiter: CurrentRecruiter,
    applications: ApplicationServiceDependency,
) -> ApplicationRead:
    return to_application_read(await applications.hire(application_id, recruiter.id))


@router.post(
    "/{application_id}/reject",
    summary="Reject an active application to your job, optionally with a reason",
    responses=APPLICATION_CHANGE_ERRORS,
)
async def reject_application(
    application_id: uuid.UUID,
    recruiter: CurrentRecruiter,
    applications: ApplicationServiceDependency,
    rejection: Annotated[ApplicationRejection | None, Body()] = None,
) -> ApplicationRead:
    reason = rejection.reason if rejection is not None else None
    return to_application_read(await applications.reject(application_id, recruiter.id, reason))


@router.post(
    "/{application_id}/withdraw",
    summary="Withdraw your own active application",
    responses=APPLICATION_CHANGE_ERRORS,
)
async def withdraw_application(
    application_id: uuid.UUID,
    candidate: CurrentCandidate,
    applications: ApplicationServiceDependency,
) -> ApplicationRead:
    return to_application_read(await applications.withdraw(application_id, candidate.id))
