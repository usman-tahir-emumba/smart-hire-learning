import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from smarthire.database import Base, TimestampColumns, postgres_enum


class JobStatus(StrEnum):
    DRAFT = "draft"
    PROCESSING = "processing"
    PUBLISHED = "published"
    FAILED = "failed"
    CLOSED = "closed"


class DescriptionSectionKind(StrEnum):
    OVERVIEW = "overview"
    REQUIREMENT = "requirement"
    RESPONSIBILITY = "responsibility"
    BENEFIT = "benefit"


class EmploymentType(StrEnum):
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    CONTRACT = "contract"
    INTERNSHIP = "internship"


class JobHiringStage(Base):
    __tablename__ = "job_hiring_stages"
    __table_args__ = (
        UniqueConstraint("job_id", "position"),
        Index("uq_job_hiring_stages_job_id_lower_name", "job_id", text("lower(name)"), unique=True),
        CheckConstraint("position >= 1", name="position"),
        CheckConstraint("length(btrim(name)) > 0", name="name"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    position: Mapped[int]
    name: Mapped[str] = mapped_column(Text)
    is_interview_stage: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class JobDescriptionSection(Base):
    __tablename__ = "job_description_sections"
    __table_args__ = (
        UniqueConstraint("job_id", "position"),
        CheckConstraint("position >= 1", name="position"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    position: Mapped[int]
    kind: Mapped[DescriptionSectionKind] = mapped_column(
        postgres_enum(DescriptionSectionKind, "description_section_kind")
    )
    content: Mapped[str] = mapped_column(Text)


class Job(TimestampColumns, Base):
    __tablename__ = "jobs"
    __table_args__ = (
        Index("ix_jobs_required_skills", "required_skills", postgresql_using="gin"),
        Index("ix_jobs_extracted_skills", "extracted_skills", postgresql_using="gin"),
        Index("ix_jobs_keywords", "keywords", postgresql_using="gin"),
        CheckConstraint("publication_attempt >= 0", name="publication_attempt"),
        CheckConstraint("min_experience >= 0", name="min_experience"),
        CheckConstraint(
            "max_applications IS NULL OR max_applications > 0", name="max_applications"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    recruiter_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recruiters.id", ondelete="RESTRICT"), index=True
    )
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[JobStatus] = mapped_column(
        postgres_enum(JobStatus, "job_status"), default=JobStatus.DRAFT, index=True
    )
    employment_type: Mapped[EmploymentType] = mapped_column(
        postgres_enum(EmploymentType, "employment_type")
    )
    required_skills: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    min_experience: Mapped[int] = mapped_column(default=0)
    max_applications: Mapped[int | None]
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    publication_attempt: Mapped[int] = mapped_column(default=0)
    publication_error: Mapped[str | None] = mapped_column(Text)
    extracted_skills: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    keywords: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)

    hiring_stages: Mapped[list[JobHiringStage]] = relationship(
        order_by=JobHiringStage.position,
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="raise",
    )
    description_sections: Mapped[list[JobDescriptionSection]] = relationship(
        order_by=JobDescriptionSection.position,
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="raise",
    )
