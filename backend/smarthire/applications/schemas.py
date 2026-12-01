import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated

from pydantic import StringConstraints

from smarthire.applications.models import ApplicationStatus
from smarthire.common.api_model import ApiModel
from smarthire.jobs.schemas import HiringStageRead

CoverLetter = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5_000)
]
RejectionReason = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1_000)
]


class ApplicationSubmission(ApiModel):
    job_id: uuid.UUID
    cover_letter: CoverLetter | None = None


class ApplicationRejection(ApiModel):
    reason: RejectionReason | None = None


class StageChangeRead(ApiModel):
    from_stage: HiringStageRead | None
    to_stage: HiringStageRead
    status: ApplicationStatus
    reason: str | None
    changed_at: datetime


class ApplicationRead(ApiModel):
    id: uuid.UUID
    job_id: uuid.UUID
    candidate_id: uuid.UUID
    status: ApplicationStatus
    current_stage: HiringStageRead
    cover_letter: str | None
    rejection_reason: str | None
    decided_at: datetime | None
    stage_history: list[StageChangeRead]
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class ApplicationListFilters:
    job_id: uuid.UUID | None
    status: ApplicationStatus | None
