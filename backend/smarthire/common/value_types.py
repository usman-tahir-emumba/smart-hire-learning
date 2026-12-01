from collections.abc import Iterable
from typing import Annotated

from pydantic import AfterValidator, BeforeValidator, EmailStr, Field, StringConstraints

MAX_SKILLS_PER_LIST = 100
MAX_SKILL_LENGTH = 100
LIKE_PATTERN_SPECIAL_CHARACTERS = ("\\", "%", "_")
LIKE_ESCAPE_CHARACTER = "\\"


def normalize_email(email: str) -> str:
    return email.strip().lower()


def normalize_skill(skill: str) -> str:
    return skill.strip().lower()


def normalize_skills(skills: Iterable[str]) -> list[str]:
    normalized_skills: list[str] = []
    for skill in skills:
        normalized = normalize_skill(skill)
        if normalized and normalized not in normalized_skills:
            normalized_skills.append(normalized)
    return normalized_skills


def empty_query_value_as_none(value: object) -> object:
    if isinstance(value, str) and value.strip() == "":
        return None
    return value


def contains_pattern(search_text: str) -> str:
    escaped = search_text.strip()
    for special_character in LIKE_PATTERN_SPECIAL_CHARACTERS:
        escaped = escaped.replace(special_character, LIKE_ESCAPE_CHARACTER + special_character)
    return f"%{escaped}%"


ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20_000)]
PhoneNumber = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
StageName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
NormalizedEmail = Annotated[EmailStr, AfterValidator(normalize_email)]
Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]
SkillList = Annotated[
    list[Annotated[str, StringConstraints(max_length=MAX_SKILL_LENGTH)]],
    Field(max_length=MAX_SKILLS_PER_LIST),
    AfterValidator(normalize_skills),
]
OptionalSearchText = Annotated[str | None, BeforeValidator(empty_query_value_as_none)]
