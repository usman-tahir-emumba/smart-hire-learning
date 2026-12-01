import uuid
from collections.abc import Iterable, Sequence
from typing import Annotated, Any

from fastapi import Depends
from sqlalchemy import ColumnElement, delete, exists, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy.orm.interfaces import LoaderOption

from smarthire.applications.models import Application
from smarthire.auth.dependencies import AuthenticatedAccount
from smarthire.common.database_errors import is_foreign_key_violation
from smarthire.common.errors import (
    ConflictError,
    DomainError,
    ForbiddenError,
    InvalidStateTransitionError,
    NotFoundError,
    ServiceUnavailableError,
)
from smarthire.common.pagination import PageRequest
from smarthire.common.value_types import LIKE_ESCAPE_CHARACTER, contains_pattern, normalize_skill
from smarthire.database import DatabaseSession
from smarthire.jobs.default_hiring_stages import DEFAULT_HIRING_STAGES
from smarthire.jobs.models import Job, JobHiringStage, JobStatus
from smarthire.jobs.schemas import HiringStageInput, JobCreate, JobListFilters, JobUpdate
from smarthire.publishing.contracts import JobPublication
from smarthire.publishing.starter import (
    PublicationStarter,
    PublicationStarterDependency,
    PublicationStartError,
)

EDITABLE_JOB_STATUSES = (JobStatus.DRAFT, JobStatus.FAILED, JobStatus.PUBLISHED)
STAGE_EDITABLE_JOB_STATUSES = (JobStatus.DRAFT, JobStatus.FAILED)
PUBLISHABLE_JOB_STATUSES = (JobStatus.DRAFT, JobStatus.FAILED)
CLOSABLE_JOB_STATUSES = (
    JobStatus.DRAFT,
    JobStatus.PROCESSING,
    JobStatus.PUBLISHED,
    JobStatus.FAILED,
)
PUBLICATION_UNAVAILABLE_MESSAGE = (
    "The publishing pipeline is unavailable; the job was marked failed, publish it again later"
)


def job_read_loaders() -> tuple[LoaderOption, ...]:
    return (selectinload(Job.hiring_stages), selectinload(Job.description_sections))


def job_not_found(job_id: uuid.UUID) -> NotFoundError:
    return NotFoundError(f"Job {job_id} not found")


def jobs_visible_to(viewer: AuthenticatedAccount | None) -> ColumnElement[bool]:
    if viewer is not None and viewer.is_recruiter:
        return or_(Job.status == JobStatus.PUBLISHED, Job.recruiter_id == viewer.id)
    return Job.status == JobStatus.PUBLISHED


def job_filter_conditions(filters: JobListFilters) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = []
    if filters.status is not None:
        conditions.append(Job.status == filters.status)
    if filters.skill:
        conditions.append(Job.required_skills.contains([normalize_skill(filters.skill)]))
    if filters.title:
        conditions.append(
            Job.title.ilike(contains_pattern(filters.title), escape=LIKE_ESCAPE_CHARACTER)
        )
    if filters.recruiter_id is not None:
        conditions.append(Job.recruiter_id == filters.recruiter_id)
    return conditions


def build_hiring_stages(stages: Iterable[HiringStageInput]) -> list[JobHiringStage]:
    return [
        JobHiringStage(
            position=position, name=stage.name, is_interview_stage=stage.is_interview_stage
        )
        for position, stage in enumerate(stages, start=1)
    ]


def explain_why_recruiter_cannot_change(
    job: Job | None,
    job_id: uuid.UUID,
    recruiter_id: uuid.UUID,
    allowed_statuses: Sequence[JobStatus],
    action: str,
) -> DomainError | None:
    if job is None:
        return job_not_found(job_id)
    if job.recruiter_id != recruiter_id:
        if job.status is not JobStatus.PUBLISHED:
            return job_not_found(job_id)
        return ForbiddenError(f"Job {job_id} belongs to another recruiter")
    if job.status not in allowed_statuses:
        return InvalidStateTransitionError(
            f"Cannot {action} job {job_id} while it is {job.status.value}"
        )
    return None


class JobService:
    def __init__(self, session: AsyncSession, publication_starter: PublicationStarter) -> None:
        self._session = session
        self._publication_starter = publication_starter

    async def create(self, recruiter_id: uuid.UUID, job_input: JobCreate) -> Job:
        job = Job(
            recruiter_id=recruiter_id,
            title=job_input.title,
            description=job_input.description,
            status=JobStatus.DRAFT,
            employment_type=job_input.employment_type,
            required_skills=job_input.required_skills,
            min_experience=job_input.min_experience,
            max_applications=job_input.max_applications,
            hiring_stages=build_hiring_stages(job_input.hiring_stages or DEFAULT_HIRING_STAGES),
        )
        self._session.add(job)
        await self._session.commit()
        return await self._load_job(job.id)

    async def list_visible(
        self, viewer: AuthenticatedAccount | None, filters: JobListFilters, page: PageRequest
    ) -> tuple[list[Job], int]:
        conditions = [jobs_visible_to(viewer), *job_filter_conditions(filters)]
        total = await self._session.scalar(select(func.count()).select_from(Job).where(*conditions))
        jobs = await self._session.scalars(
            select(Job)
            .where(*conditions)
            .options(*job_read_loaders())
            .order_by(Job.created_at.desc(), Job.id.desc())
            .limit(page.limit)
            .offset(page.offset)
        )
        return list(jobs), total or 0

    async def get_visible(self, job_id: uuid.UUID, viewer: AuthenticatedAccount | None) -> Job:
        job = await self._session.scalar(
            select(Job)
            .where(Job.id == job_id, jobs_visible_to(viewer))
            .options(*job_read_loaders())
        )
        if job is None:
            raise job_not_found(job_id)
        return job

    async def update(self, job_id: uuid.UUID, recruiter_id: uuid.UUID, changes: JobUpdate) -> Job:
        provided_changes = changes.model_dump(exclude_unset=True)
        if not provided_changes:
            await self._ensure_recruiter_may_change(
                job_id, recruiter_id, EDITABLE_JOB_STATUSES, "update"
            )
            return await self._load_job(job_id)
        return await self._apply_status_guarded_update(
            job_id, recruiter_id, EDITABLE_JOB_STATUSES, provided_changes, "update"
        )

    async def publish(self, job_id: uuid.UUID, recruiter_id: uuid.UUID) -> Job:
        attempt = await self._session.scalar(
            update(Job)
            .where(
                Job.id == job_id,
                Job.recruiter_id == recruiter_id,
                Job.status.in_(PUBLISHABLE_JOB_STATUSES),
            )
            .values(
                status=JobStatus.PROCESSING,
                publication_attempt=Job.publication_attempt + 1,
                publication_error=None,
                updated_at=func.now(),
            )
            .returning(Job.publication_attempt)
            .execution_options(synchronize_session=False)
        )
        if attempt is None:
            await self._session.rollback()
            raise await self._explain_rejected_change(
                job_id, recruiter_id, PUBLISHABLE_JOB_STATUSES, "publish"
            )
        await self._session.commit()
        publication = JobPublication(job_id=str(job_id), attempt=attempt)
        try:
            await self._publication_starter.start(publication)
        except PublicationStartError as error:
            await self._mark_publication_unavailable(publication)
            raise ServiceUnavailableError(PUBLICATION_UNAVAILABLE_MESSAGE) from error
        return await self._load_job(job_id)

    async def close(self, job_id: uuid.UUID, recruiter_id: uuid.UUID) -> Job:
        return await self._apply_status_guarded_update(
            job_id,
            recruiter_id,
            CLOSABLE_JOB_STATUSES,
            {"status": JobStatus.CLOSED},
            "close",
        )

    async def reopen(self, job_id: uuid.UUID, recruiter_id: uuid.UUID) -> Job:
        return await self._apply_status_guarded_update(
            job_id,
            recruiter_id,
            (JobStatus.CLOSED,),
            {"status": JobStatus.DRAFT, "published_at": None},
            "reopen",
        )

    async def replace_hiring_stages(
        self, job_id: uuid.UUID, recruiter_id: uuid.UUID, stages: Sequence[HiringStageInput]
    ) -> Job:
        locked_job = await self._session.scalar(
            select(Job).where(Job.id == job_id).with_for_update()
        )
        rejection = explain_why_recruiter_cannot_change(
            locked_job, job_id, recruiter_id, STAGE_EDITABLE_JOB_STATUSES, "change hiring stages of"
        )
        if rejection is not None:
            await self._session.rollback()
            raise rejection
        if await self._has_applications(job_id):
            await self._session.rollback()
            raise InvalidStateTransitionError(
                f"Cannot change hiring stages of job {job_id}: it already has applications"
            )
        await self._session.execute(delete(JobHiringStage).where(JobHiringStage.job_id == job_id))
        for stage in build_hiring_stages(stages):
            stage.job_id = job_id
            self._session.add(stage)
        await self._session.execute(
            update(Job).where(Job.id == job_id).values(updated_at=func.now())
        )
        await self._session.commit()
        return await self._load_job(job_id)

    async def delete_by_id(self, job_id: uuid.UUID, recruiter_id: uuid.UUID) -> None:
        try:
            deleted_job_id = await self._session.scalar(
                delete(Job)
                .where(Job.id == job_id, Job.recruiter_id == recruiter_id)
                .returning(Job.id)
            )
        except IntegrityError as error:
            await self._session.rollback()
            if is_foreign_key_violation(error):
                raise ConflictError(
                    f"Job {job_id} has applications and cannot be deleted; close it instead"
                ) from error
            raise
        if deleted_job_id is None:
            await self._session.rollback()
            raise await self._explain_rejected_change(
                job_id, recruiter_id, tuple(JobStatus), "delete"
            )
        await self._session.commit()

    async def _mark_publication_unavailable(self, publication: JobPublication) -> None:
        await self._session.execute(
            update(Job)
            .where(
                Job.id == uuid.UUID(publication.job_id),
                Job.status == JobStatus.PROCESSING,
                Job.publication_attempt == publication.attempt,
            )
            .values(
                status=JobStatus.FAILED,
                publication_error=PUBLICATION_UNAVAILABLE_MESSAGE,
                updated_at=func.now(),
            )
            .execution_options(synchronize_session=False)
        )
        await self._session.commit()

    async def _has_applications(self, job_id: uuid.UUID) -> bool:
        return bool(
            await self._session.scalar(select(exists().where(Application.job_id == job_id)))
        )

    async def _apply_status_guarded_update(
        self,
        job_id: uuid.UUID,
        recruiter_id: uuid.UUID,
        allowed_statuses: Sequence[JobStatus],
        changes: dict[str, Any],
        action: str,
    ) -> Job:
        updated_job_id = await self._session.scalar(
            update(Job)
            .where(
                Job.id == job_id,
                Job.recruiter_id == recruiter_id,
                Job.status.in_(allowed_statuses),
            )
            .values(**changes, updated_at=func.now())
            .returning(Job.id)
            .execution_options(synchronize_session=False)
        )
        if updated_job_id is None:
            await self._session.rollback()
            raise await self._explain_rejected_change(
                job_id, recruiter_id, allowed_statuses, action
            )
        await self._session.commit()
        return await self._load_job(job_id)

    async def _ensure_recruiter_may_change(
        self,
        job_id: uuid.UUID,
        recruiter_id: uuid.UUID,
        allowed_statuses: Sequence[JobStatus],
        action: str,
    ) -> None:
        rejection = await self._find_rejection(job_id, recruiter_id, allowed_statuses, action)
        if rejection is not None:
            raise rejection

    async def _explain_rejected_change(
        self,
        job_id: uuid.UUID,
        recruiter_id: uuid.UUID,
        allowed_statuses: Sequence[JobStatus],
        action: str,
    ) -> DomainError:
        rejection = await self._find_rejection(job_id, recruiter_id, allowed_statuses, action)
        if rejection is not None:
            return rejection
        return InvalidStateTransitionError(
            f"Job {job_id} changed while it was being updated; retry the request"
        )

    async def _find_rejection(
        self,
        job_id: uuid.UUID,
        recruiter_id: uuid.UUID,
        allowed_statuses: Sequence[JobStatus],
        action: str,
    ) -> DomainError | None:
        job = await self._session.get(Job, job_id, populate_existing=True)
        return explain_why_recruiter_cannot_change(
            job, job_id, recruiter_id, allowed_statuses, action
        )

    async def _load_job(self, job_id: uuid.UUID) -> Job:
        return (
            await self._session.scalars(
                select(Job)
                .where(Job.id == job_id)
                .options(*job_read_loaders())
                .execution_options(populate_existing=True)
            )
        ).one()


def get_job_service(
    session: DatabaseSession, publication_starter: PublicationStarterDependency
) -> JobService:
    return JobService(session, publication_starter)


JobServiceDependency = Annotated[JobService, Depends(get_job_service)]
