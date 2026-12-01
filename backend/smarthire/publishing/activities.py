import uuid

from sqlalchemy import ColumnElement, and_, delete, func, select, update
from temporalio import activity

from smarthire.database import get_session_factory
from smarthire.jobs.models import DescriptionSectionKind, Job, JobDescriptionSection, JobStatus
from smarthire.publishing.contracts import (
    DescriptionSectionData,
    JobContent,
    JobPublication,
    PublicationAnalysis,
    PublicationContent,
    PublicationFailure,
    SkillsAndKeywords,
)
from smarthire.publishing.description_analysis import (
    break_down_description,
    extract_keywords,
    extract_skills,
)

MAX_FAILURE_REASON_LENGTH = 500


def is_current_processing_attempt(publication: JobPublication) -> ColumnElement[bool]:
    return and_(
        Job.id == uuid.UUID(publication.job_id),
        Job.status == JobStatus.PROCESSING,
        Job.publication_attempt == publication.attempt,
    )


@activity.defn
async def load_publication_content(publication: JobPublication) -> PublicationContent:
    async with get_session_factory()() as session:
        job = await session.scalar(select(Job).where(is_current_processing_attempt(publication)))
        if job is None:
            return PublicationContent(available=False)
        return PublicationContent(
            available=True,
            content=JobContent(
                description=job.description, required_skills=list(job.required_skills)
            ),
        )


@activity.defn
async def extract_skills_and_keywords(content: JobContent) -> SkillsAndKeywords:
    return SkillsAndKeywords(
        skills=extract_skills(content.description, content.required_skills),
        keywords=extract_keywords(content.description),
    )


@activity.defn
async def break_down_job_description(content: JobContent) -> list[DescriptionSectionData]:
    return [
        DescriptionSectionData(kind=section.kind.value, content=section.content)
        for section in break_down_description(content.description)
    ]


@activity.defn
async def finalize_publication(analysis: PublicationAnalysis) -> bool:
    publication = analysis.publication
    job_id = uuid.UUID(publication.job_id)
    async with get_session_factory()() as session:
        published_job_id = await session.scalar(
            update(Job)
            .where(is_current_processing_attempt(publication))
            .values(
                status=JobStatus.PUBLISHED,
                published_at=func.coalesce(Job.published_at, func.now()),
                extracted_skills=analysis.skills_and_keywords.skills,
                keywords=analysis.skills_and_keywords.keywords,
                publication_error=None,
                updated_at=func.now(),
            )
            .returning(Job.id)
        )
        if published_job_id is None:
            await session.rollback()
            return await was_already_published(publication)
        await session.execute(
            delete(JobDescriptionSection).where(JobDescriptionSection.job_id == job_id)
        )
        session.add_all(
            JobDescriptionSection(
                job_id=job_id,
                position=position,
                kind=DescriptionSectionKind(section.kind),
                content=section.content,
            )
            for position, section in enumerate(analysis.sections, start=1)
        )
        await session.commit()
        return True


async def was_already_published(publication: JobPublication) -> bool:
    async with get_session_factory()() as session:
        job = await session.get(Job, uuid.UUID(publication.job_id))
        return (
            job is not None
            and job.status is JobStatus.PUBLISHED
            and job.publication_attempt == publication.attempt
        )


@activity.defn
async def record_publication_failure(failure: PublicationFailure) -> None:
    async with get_session_factory()() as session:
        await session.execute(
            update(Job)
            .where(is_current_processing_attempt(failure.publication))
            .values(
                status=JobStatus.FAILED,
                publication_error=failure.reason[:MAX_FAILURE_REASON_LENGTH],
                updated_at=func.now(),
            )
        )
        await session.commit()


PUBLICATION_ACTIVITIES = (
    load_publication_content,
    extract_skills_and_keywords,
    break_down_job_description,
    finalize_publication,
    record_publication_failure,
)
