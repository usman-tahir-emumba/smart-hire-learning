import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, Field, NonNegativeInt, PositiveInt
from pydantic_core import PydanticCustomError

from smarthire.common.api_model import ApiModel, optional_but_not_nullable
from smarthire.common.value_types import LongText, ShortText, SkillList, StageName
from smarthire.jobs.models import DescriptionSectionKind, EmploymentType, JobStatus

MAX_HIRING_STAGES_PER_JOB = 20


class HiringStageInput(ApiModel):
    name: StageName
    is_interview_stage: bool = False


def reject_duplicate_stage_names(stages: list[HiringStageInput]) -> list[HiringStageInput]:
    seen_names: set[str] = set()
    for stage in stages:
        comparable_name = stage.name.casefold()
        if comparable_name in seen_names:
            raise PydanticCustomError(
                "duplicate_hiring_stage",
                "Hiring stage names must be unique within a job; '{name}' appears more than once",
                {"name": stage.name},
            )
        seen_names.add(comparable_name)
    return stages


HiringStageInputList = Annotated[
    list[HiringStageInput],
    Field(min_length=1, max_length=MAX_HIRING_STAGES_PER_JOB),
    AfterValidator(reject_duplicate_stage_names),
]


class JobCreate(ApiModel):
    title: ShortText
    description: LongText
    employment_type: EmploymentType
    required_skills: SkillList = Field(default_factory=list)
    min_experience: NonNegativeInt = 0
    max_applications: PositiveInt | None = None
    hiring_stages: HiringStageInputList | None = None


class JobUpdate(ApiModel):
    title: ShortText = optional_but_not_nullable()
    description: LongText = optional_but_not_nullable()
    employment_type: EmploymentType = optional_but_not_nullable()
    required_skills: SkillList = optional_but_not_nullable()
    min_experience: NonNegativeInt = optional_but_not_nullable()
    max_applications: PositiveInt | None = None


class HiringStagesReplacement(ApiModel):
    hiring_stages: HiringStageInputList


class HiringStageRead(ApiModel):
    position: int
    name: str
    is_interview_stage: bool


class DescriptionSectionRead(ApiModel):
    position: int
    kind: DescriptionSectionKind
    content: str


class JobRead(ApiModel):
    id: uuid.UUID
    recruiter_id: uuid.UUID
    title: str
    description: str
    status: JobStatus
    employment_type: EmploymentType
    required_skills: list[str]
    min_experience: int
    max_applications: int | None
    hiring_stages: list[HiringStageRead]
    published_at: datetime | None
    publication_error: str | None
    extracted_skills: list[str]
    keywords: list[str]
    description_sections: list[DescriptionSectionRead]
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class JobListFilters:
    status: JobStatus | None
    skill: str | None
    title: str | None
    recruiter_id: uuid.UUID | None
