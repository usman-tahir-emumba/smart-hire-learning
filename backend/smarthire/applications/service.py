import hashlib
import json
import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends
from sqlalchemy import ColumnElement, exists, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy.orm.interfaces import LoaderOption

from smarthire.applications.models import (
    DECIDED_APPLICATION_STATUSES,
    Application,
    ApplicationIdempotencyKey,
    ApplicationStageChange,
    ApplicationStatus,
)
from smarthire.applications.schemas import ApplicationListFilters, ApplicationSubmission
from smarthire.auth.dependencies import AuthenticatedAccount
from smarthire.candidates.models import Candidate
from smarthire.common.database_errors import is_unique_violation
from smarthire.common.errors import (
    ApplicationLimitReachedError,
    DomainError,
    DuplicateApplicationError,
    IdempotencyKeyReusedError,
    InvalidStateTransitionError,
    NotEligibleError,
    NotFoundError,
)
from smarthire.common.pagination import PageRequest
from smarthire.config import get_settings
from smarthire.database import DatabaseSession
from smarthire.jobs.models import Job, JobHiringStage, JobStatus


@dataclass(frozen=True)
class SubmittedApplication:
    application: Application
    replayed: bool


def application_not_found(application_id: uuid.UUID) -> NotFoundError:
    return NotFoundError(f"Application {application_id} not found")


def duplicate_application(job_id: uuid.UUID) -> DuplicateApplicationError:
    return DuplicateApplicationError(f"You have already applied to job {job_id}")


def request_fingerprint(submission: ApplicationSubmission) -> str:
    canonical = json.dumps(
        submission.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def application_read_loaders() -> tuple[LoaderOption, ...]:
    return (
        selectinload(Application.current_stage),
        selectinload(Application.stage_history).selectinload(ApplicationStageChange.from_stage),
        selectinload(Application.stage_history).selectinload(ApplicationStageChange.to_stage),
    )


def applications_visible_to(viewer: AuthenticatedAccount) -> ColumnElement[bool]:
    if viewer.is_recruiter:
        return Application.job_id.in_(select(Job.id).where(Job.recruiter_id == viewer.id))
    return Application.candidate_id == viewer.id


def application_filter_conditions(filters: ApplicationListFilters) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = []
    if filters.job_id is not None:
        conditions.append(Application.job_id == filters.job_id)
    if filters.status is not None:
        conditions.append(Application.status == filters.status)
    return conditions


def explain_why_not_active(application: Application, action: str) -> DomainError | None:
    if application.status is ApplicationStatus.ACTIVE:
        return None
    return InvalidStateTransitionError(
        f"Application {application.id} is {application.status.value}; "
        f"only active applications can be {action}"
    )


class ApplicationService:
    def __init__(self, session: AsyncSession, max_active_applications_per_candidate: int) -> None:
        self._session = session
        self._max_active_applications_per_candidate = max_active_applications_per_candidate

    async def submit(
        self,
        candidate_id: uuid.UUID,
        submission: ApplicationSubmission,
        idempotency_key: str | None,
    ) -> SubmittedApplication:
        fingerprint = request_fingerprint(submission)
        if idempotency_key is not None:
            replay = await self._replay_if_known(candidate_id, idempotency_key, fingerprint)
            if replay is not None:
                return replay
        job = await self._lock_job_open_for_applications(submission.job_id)
        if idempotency_key is not None:
            replay = await self._replay_if_known(candidate_id, idempotency_key, fingerprint)
            if replay is not None:
                return replay
        experience_years = await self._lock_candidate_experience(candidate_id)
        violation = await self._find_rule_violation(job, candidate_id, experience_years)
        if violation is not None:
            await self._session.rollback()
            raise violation
        first_stage_id = await self._first_stage_id(job.id)
        application_id = uuid.uuid4()
        application = Application(
            id=application_id,
            job_id=job.id,
            candidate_id=candidate_id,
            status=ApplicationStatus.ACTIVE,
            current_stage_id=first_stage_id,
            cover_letter=submission.cover_letter,
            stage_history=[
                ApplicationStageChange(
                    from_stage_id=None,
                    to_stage_id=first_stage_id,
                    status=ApplicationStatus.ACTIVE,
                    changed_by_id=candidate_id,
                )
            ],
        )
        self._session.add(application)
        if idempotency_key is not None:
            self._session.add(
                ApplicationIdempotencyKey(
                    account_id=candidate_id,
                    key=idempotency_key,
                    request_fingerprint=fingerprint,
                    application_id=application_id,
                )
            )
        try:
            await self._session.flush()
            await self._session.commit()
        except IntegrityError as error:
            await self._session.rollback()
            if not is_unique_violation(error):
                raise
            if idempotency_key is not None:
                replay = await self._replay_if_known(candidate_id, idempotency_key, fingerprint)
                if replay is not None:
                    return replay
            raise duplicate_application(submission.job_id) from error
        return SubmittedApplication(application=await self._load(application_id), replayed=False)

    async def list_visible(
        self,
        viewer: AuthenticatedAccount,
        filters: ApplicationListFilters,
        page: PageRequest,
    ) -> tuple[list[Application], int]:
        conditions = [applications_visible_to(viewer), *application_filter_conditions(filters)]
        total = await self._session.scalar(
            select(func.count()).select_from(Application).where(*conditions)
        )
        applications = await self._session.scalars(
            select(Application)
            .where(*conditions)
            .options(*application_read_loaders())
            .order_by(Application.created_at.desc(), Application.id.desc())
            .limit(page.limit)
            .offset(page.offset)
        )
        return list(applications), total or 0

    async def get_visible(
        self, application_id: uuid.UUID, viewer: AuthenticatedAccount
    ) -> Application:
        application = await self._session.scalar(
            select(Application)
            .where(Application.id == application_id, applications_visible_to(viewer))
            .options(*application_read_loaders())
        )
        if application is None:
            raise application_not_found(application_id)
        return application

    async def advance(self, application_id: uuid.UUID, recruiter_id: uuid.UUID) -> Application:
        application = await self._lock_for_recruiter(application_id, recruiter_id)
        await self._ensure_active(application, "advanced")
        next_stage_id = await self._session.scalar(
            select(JobHiringStage.id)
            .where(
                JobHiringStage.job_id == application.job_id,
                JobHiringStage.position
                > select(JobHiringStage.position)
                .where(JobHiringStage.id == application.current_stage_id)
                .scalar_subquery(),
            )
            .order_by(JobHiringStage.position)
            .limit(1)
        )
        if next_stage_id is None:
            await self._session.rollback()
            raise InvalidStateTransitionError(
                f"Application {application_id} is already at the final hiring stage; "
                "hire or reject it instead"
            )
        return await self._record_change(
            application, recruiter_id, ApplicationStatus.ACTIVE, to_stage_id=next_stage_id
        )

    async def hire(self, application_id: uuid.UUID, recruiter_id: uuid.UUID) -> Application:
        application = await self._lock_for_recruiter(application_id, recruiter_id)
        await self._ensure_active(application, "hired")
        return await self._record_change(application, recruiter_id, ApplicationStatus.HIRED)

    async def reject(
        self, application_id: uuid.UUID, recruiter_id: uuid.UUID, reason: str | None
    ) -> Application:
        application = await self._lock_for_recruiter(application_id, recruiter_id)
        await self._ensure_active(application, "rejected")
        return await self._record_change(
            application, recruiter_id, ApplicationStatus.REJECTED, reason=reason
        )

    async def withdraw(self, application_id: uuid.UUID, candidate_id: uuid.UUID) -> Application:
        application = await self._lock_for_candidate(application_id, candidate_id)
        await self._ensure_active(application, "withdrawn")
        return await self._record_change(application, candidate_id, ApplicationStatus.WITHDRAWN)

    async def _replay_if_known(
        self, candidate_id: uuid.UUID, idempotency_key: str, fingerprint: str
    ) -> SubmittedApplication | None:
        record = await self._session.scalar(
            select(ApplicationIdempotencyKey)
            .where(
                ApplicationIdempotencyKey.account_id == candidate_id,
                ApplicationIdempotencyKey.key == idempotency_key,
            )
            .execution_options(populate_existing=True)
        )
        if record is None:
            return None
        same_request = record.request_fingerprint == fingerprint
        application_id = record.application_id
        await self._session.rollback()
        if not same_request:
            raise IdempotencyKeyReusedError(
                "This Idempotency-Key was already used for a different application request; "
                "use a new key for a new request"
            )
        return SubmittedApplication(application=await self._load(application_id), replayed=True)

    async def _lock_job_open_for_applications(self, job_id: uuid.UUID) -> Job:
        job = await self._session.scalar(
            select(Job)
            .where(Job.id == job_id, Job.status == JobStatus.PUBLISHED)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if job is None:
            await self._session.rollback()
            raise NotFoundError(f"Job {job_id} not found or not accepting applications")
        return job

    async def _lock_candidate_experience(self, candidate_id: uuid.UUID) -> int:
        experience_years = await self._session.scalar(
            select(Candidate.experience_years).where(Candidate.id == candidate_id).with_for_update()
        )
        if experience_years is None:
            await self._session.rollback()
            raise NotFoundError(f"Candidate {candidate_id} not found")
        return experience_years

    async def _find_rule_violation(
        self, job: Job, candidate_id: uuid.UUID, experience_years: int
    ) -> DomainError | None:
        already_applied = await self._session.scalar(
            select(
                exists().where(
                    Application.candidate_id == candidate_id, Application.job_id == job.id
                )
            )
        )
        if already_applied:
            return duplicate_application(job.id)
        if experience_years < job.min_experience:
            return NotEligibleError(
                f"Job {job.id} requires at least {job.min_experience} years of experience; "
                f"your profile has {experience_years}",
                details={"experienceYears": [f"must be at least {job.min_experience}"]},
            )
        if job.max_applications is not None:
            received = await self._count_applications(
                Application.job_id == job.id, Application.status != ApplicationStatus.WITHDRAWN
            )
            if received >= job.max_applications:
                return ApplicationLimitReachedError(
                    f"Job {job.id} has reached its limit of {job.max_applications} applications"
                )
        active = await self._count_applications(
            Application.candidate_id == candidate_id,
            Application.status == ApplicationStatus.ACTIVE,
        )
        if active >= self._max_active_applications_per_candidate:
            return ApplicationLimitReachedError(
                f"You already have {active} active applications, the maximum allowed; "
                "withdraw one before applying to another job"
            )
        return None

    async def _count_applications(self, *conditions: ColumnElement[bool]) -> int:
        count = await self._session.scalar(
            select(func.count()).select_from(Application).where(*conditions)
        )
        return count or 0

    async def _first_stage_id(self, job_id: uuid.UUID) -> uuid.UUID:
        return (
            await self._session.scalars(
                select(JobHiringStage.id)
                .where(JobHiringStage.job_id == job_id)
                .order_by(JobHiringStage.position)
                .limit(1)
            )
        ).one()

    async def _lock_for_recruiter(
        self, application_id: uuid.UUID, recruiter_id: uuid.UUID
    ) -> Application:
        return await self._lock_application(
            application_id,
            Application.job_id.in_(select(Job.id).where(Job.recruiter_id == recruiter_id)),
        )

    async def _lock_for_candidate(
        self, application_id: uuid.UUID, candidate_id: uuid.UUID
    ) -> Application:
        return await self._lock_application(
            application_id, Application.candidate_id == candidate_id
        )

    async def _lock_application(
        self, application_id: uuid.UUID, owned_by_caller: ColumnElement[bool]
    ) -> Application:
        application = await self._session.scalar(
            select(Application)
            .where(Application.id == application_id, owned_by_caller)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if application is None:
            await self._session.rollback()
            raise application_not_found(application_id)
        return application

    async def _ensure_active(self, application: Application, action: str) -> None:
        rejection = explain_why_not_active(application, action)
        if rejection is not None:
            await self._session.rollback()
            raise rejection

    async def _record_change(
        self,
        application: Application,
        actor_id: uuid.UUID,
        status: ApplicationStatus,
        to_stage_id: uuid.UUID | None = None,
        reason: str | None = None,
    ) -> Application:
        application_id = application.id
        from_stage_id = application.current_stage_id
        target_stage_id = to_stage_id or from_stage_id
        application.status = status
        application.current_stage_id = target_stage_id
        if status in DECIDED_APPLICATION_STATUSES:
            application.decided_at = func.now()
        if status is ApplicationStatus.REJECTED:
            application.rejection_reason = reason
        self._session.add(
            ApplicationStageChange(
                application_id=application_id,
                from_stage_id=from_stage_id,
                to_stage_id=target_stage_id,
                status=status,
                changed_by_id=actor_id,
                reason=reason,
            )
        )
        await self._session.commit()
        return await self._load(application_id)

    async def _load(self, application_id: uuid.UUID) -> Application:
        return (
            await self._session.scalars(
                select(Application)
                .where(Application.id == application_id)
                .options(*application_read_loaders())
                .execution_options(populate_existing=True)
            )
        ).one()


def get_application_service(session: DatabaseSession) -> ApplicationService:
    return ApplicationService(session, get_settings().max_active_applications_per_candidate)


ApplicationServiceDependency = Annotated[ApplicationService, Depends(get_application_service)]
