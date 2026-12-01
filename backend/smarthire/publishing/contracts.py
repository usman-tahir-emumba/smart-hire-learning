from dataclasses import dataclass, field
from enum import StrEnum


@dataclass(frozen=True)
class JobPublication:
    job_id: str
    attempt: int

    @property
    def workflow_id(self) -> str:
        return f"job-publication-{self.job_id}-{self.attempt}"


@dataclass(frozen=True)
class JobContent:
    description: str
    required_skills: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class PublicationContent:
    available: bool
    content: JobContent | None = None


@dataclass(frozen=True)
class SkillsAndKeywords:
    skills: list[str]
    keywords: list[str]


@dataclass(frozen=True)
class DescriptionSectionData:
    kind: str
    content: str


@dataclass(frozen=True)
class PublicationAnalysis:
    publication: JobPublication
    skills_and_keywords: SkillsAndKeywords
    sections: list[DescriptionSectionData]


@dataclass(frozen=True)
class PublicationFailure:
    publication: JobPublication
    reason: str


class PublicationOutcome(StrEnum):
    PUBLISHED = "published"
    FAILED = "failed"
    SUPERSEDED = "superseded"
