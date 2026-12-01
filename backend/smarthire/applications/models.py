import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from smarthire.database import Base, TimestampColumns, postgres_enum
from smarthire.jobs.models import JobHiringStage


class ApplicationStatus(StrEnum):
    ACTIVE = "active"
    HIRED = "hired"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


DECIDED_APPLICATION_STATUSES = (ApplicationStatus.HIRED, ApplicationStatus.REJECTED)


class ApplicationStageChange(Base):
    __tablename__ = "application_stage_changes"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True
    )
    from_stage_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("job_hiring_stages.id", ondelete="RESTRICT")
    )
    to_stage_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("job_hiring_stages.id", ondelete="RESTRICT")
    )
    status: Mapped[ApplicationStatus] = mapped_column(
        postgres_enum(ApplicationStatus, "application_status")
    )
    changed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("user_accounts.id", ondelete="SET NULL")
    )
    reason: Mapped[str | None] = mapped_column(Text)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    from_stage: Mapped[JobHiringStage | None] = relationship(
        foreign_keys=[from_stage_id], lazy="raise"
    )
    to_stage: Mapped[JobHiringStage] = relationship(foreign_keys=[to_stage_id], lazy="raise")


class Application(TimestampColumns, Base):
    __tablename__ = "applications"
    __table_args__ = (
        UniqueConstraint("candidate_id", "job_id"),
        CheckConstraint(
            "(status IN ('hired', 'rejected')) = (decided_at IS NOT NULL)",
            name="decided_at_matches_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("jobs.id", ondelete="RESTRICT"), index=True
    )
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[ApplicationStatus] = mapped_column(
        postgres_enum(ApplicationStatus, "application_status"),
        default=ApplicationStatus.ACTIVE,
        index=True,
    )
    current_stage_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("job_hiring_stages.id", ondelete="RESTRICT")
    )
    cover_letter: Mapped[str | None] = mapped_column(Text)
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    current_stage: Mapped[JobHiringStage] = relationship(lazy="raise")
    stage_history: Mapped[list[ApplicationStageChange]] = relationship(
        order_by=ApplicationStageChange.id,
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="raise",
    )


class ApplicationIdempotencyKey(Base):
    __tablename__ = "application_idempotency_keys"

    account_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("user_accounts.id", ondelete="CASCADE"), primary_key=True
    )
    key: Mapped[str] = mapped_column(Text, primary_key=True)
    request_fingerprint: Mapped[str] = mapped_column(Text)
    application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
