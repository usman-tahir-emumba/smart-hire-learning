import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from pydantic import BeforeValidator

from smarthire.auth.dependencies import CurrentRecruiter, OptionalAccount
from smarthire.common.error_envelope import documented_errors
from smarthire.common.pagination import Page, PageRequestQuery
from smarthire.common.value_types import OptionalSearchText, empty_query_value_as_none
from smarthire.jobs.models import Job, JobStatus
from smarthire.jobs.schemas import (
    HiringStagesReplacement,
    JobCreate,
    JobListFilters,
    JobRead,
    JobUpdate,
)
from smarthire.jobs.service import JobServiceDependency

router = APIRouter(prefix="/jobs", tags=["jobs"])

RECRUITER_JOB_CHANGE_ERRORS = documented_errors(401, 403, 404, 409, 422)


def read_job_list_filters(
    status: Annotated[JobStatus | None, BeforeValidator(empty_query_value_as_none), Query()] = None,
    skill: Annotated[OptionalSearchText, Query()] = None,
    title: Annotated[OptionalSearchText, Query()] = None,
    recruiter_id: Annotated[
        uuid.UUID | None, BeforeValidator(empty_query_value_as_none), Query(alias="recruiterId")
    ] = None,
) -> JobListFilters:
    return JobListFilters(status=status, skill=skill, title=title, recruiter_id=recruiter_id)


def to_job_read(job: Job) -> JobRead:
    return JobRead.model_validate(job)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    summary="Create a draft job owned by the calling recruiter",
    responses=documented_errors(400, 401, 403, 422),
)
async def create_job(
    job_input: JobCreate, recruiter: CurrentRecruiter, jobs: JobServiceDependency
) -> JobRead:
    return to_job_read(await jobs.create(recruiter.id, job_input))


@router.get(
    "",
    summary="Browse jobs: published jobs, plus the calling recruiter's own jobs in any status",
    responses=documented_errors(401, 422),
)
async def list_jobs(
    viewer: OptionalAccount,
    filters: Annotated[JobListFilters, Depends(read_job_list_filters)],
    page: PageRequestQuery,
    jobs: JobServiceDependency,
) -> Page[JobRead]:
    items, total = await jobs.list_visible(viewer, filters, page)
    return Page[JobRead](
        items=[to_job_read(item) for item in items],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


@router.get(
    "/{job_id}",
    summary="Get a job with its hiring stages",
    responses=documented_errors(401, 404, 422),
)
async def get_job(
    job_id: uuid.UUID, viewer: OptionalAccount, jobs: JobServiceDependency
) -> JobRead:
    return to_job_read(await jobs.get_visible(job_id, viewer))


@router.patch(
    "/{job_id}",
    summary="Update your own job (rejected once closed)",
    responses=documented_errors(400, 401, 403, 404, 409, 422),
)
async def update_job(
    job_id: uuid.UUID,
    changes: JobUpdate,
    recruiter: CurrentRecruiter,
    jobs: JobServiceDependency,
) -> JobRead:
    return to_job_read(await jobs.update(job_id, recruiter.id, changes))


@router.put(
    "/{job_id}/hiring-stages",
    summary="Replace the ordered hiring stages of your own draft or failed job",
    responses=documented_errors(400, 401, 403, 404, 409, 422),
)
async def replace_hiring_stages(
    job_id: uuid.UUID,
    replacement: HiringStagesReplacement,
    recruiter: CurrentRecruiter,
    jobs: JobServiceDependency,
) -> JobRead:
    return to_job_read(
        await jobs.replace_hiring_stages(job_id, recruiter.id, replacement.hiring_stages)
    )


@router.post(
    "/{job_id}/publish",
    status_code=status.HTTP_202_ACCEPTED,
    summary=(
        "Start publishing your own draft or failed job: it moves to processing and becomes "
        "published once skill extraction and description breakdown complete"
    ),
    responses=documented_errors(401, 403, 404, 409, 422, 503),
)
async def publish_job(
    job_id: uuid.UUID, recruiter: CurrentRecruiter, jobs: JobServiceDependency
) -> JobRead:
    return to_job_read(await jobs.publish(job_id, recruiter.id))


@router.post(
    "/{job_id}/close",
    summary="Close your own job unless it is already closed",
    responses=RECRUITER_JOB_CHANGE_ERRORS,
)
async def close_job(
    job_id: uuid.UUID, recruiter: CurrentRecruiter, jobs: JobServiceDependency
) -> JobRead:
    return to_job_read(await jobs.close(job_id, recruiter.id))


@router.post(
    "/{job_id}/reopen",
    summary="Reopen your own closed job as a draft",
    responses=RECRUITER_JOB_CHANGE_ERRORS,
)
async def reopen_job(
    job_id: uuid.UUID, recruiter: CurrentRecruiter, jobs: JobServiceDependency
) -> JobRead:
    return to_job_read(await jobs.reopen(job_id, recruiter.id))


@router.delete(
    "/{job_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete your own job and its hiring stages (refused once it has applications)",
    responses=documented_errors(401, 403, 404, 409, 422),
)
async def delete_job(
    job_id: uuid.UUID, recruiter: CurrentRecruiter, jobs: JobServiceDependency
) -> None:
    await jobs.delete_by_id(job_id, recruiter.id)
