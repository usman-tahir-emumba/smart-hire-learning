import uuid
from dataclasses import dataclass
from datetime import datetime

from pydantic import Field, HttpUrl, NonNegativeInt

from smarthire.common.api_model import ApiModel, optional_but_not_nullable
from smarthire.common.value_types import (
    NormalizedEmail,
    Password,
    PhoneNumber,
    ShortText,
    SkillList,
)

ResumeUrl = HttpUrl


class CandidateRegistration(ApiModel):
    email: NormalizedEmail
    password: Password
    full_name: ShortText
    phone: PhoneNumber | None = None
    headline: ShortText | None = None
    experience_years: NonNegativeInt = 0
    skills: SkillList = Field(default_factory=list)
    resume_url: ResumeUrl | None = None


class CandidateUpdate(ApiModel):
    full_name: ShortText = optional_but_not_nullable()
    phone: PhoneNumber | None = None
    headline: ShortText | None = None
    experience_years: NonNegativeInt = optional_but_not_nullable()
    skills: SkillList = optional_but_not_nullable()
    resume_url: ResumeUrl | None = None


class CandidateRead(ApiModel):
    id: uuid.UUID
    email: str
    full_name: str
    phone: str | None
    headline: str | None
    experience_years: int
    skills: list[str]
    resume_url: str | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class CandidateListFilters:
    skill: str | None
    name: str | None
    min_experience: int | None
