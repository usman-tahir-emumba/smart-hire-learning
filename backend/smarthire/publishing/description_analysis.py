import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

from smarthire.common.value_types import normalize_skills
from smarthire.jobs.models import DescriptionSectionKind
from smarthire.publishing.vocabulary import KNOWN_SKILLS, STOPWORDS

MAX_KEYWORDS = 15
MAX_DESCRIPTION_SECTIONS = 200
MAX_HEADING_LENGTH = 60
MIN_KEYWORD_LENGTH = 3
MAX_HEADING_WORDS_WITHOUT_COLON = 5

HEADING_PHRASES: dict[DescriptionSectionKind, tuple[str, ...]] = {
    DescriptionSectionKind.REQUIREMENT: (
        "requirement",
        "qualification",
        "must have",
        "nice to have",
        "what you bring",
        "what we're looking for",
        "what we are looking for",
        "who you are",
        "about you",
        "you have",
        "required skills",
        "skills and experience",
        "skills & experience",
        "your experience",
    ),
    DescriptionSectionKind.RESPONSIBILITY: (
        "responsibilit",
        "what you'll do",
        "what you will do",
        "duties",
        "your role",
        "the role",
        "day to day",
        "day-to-day",
    ),
    DescriptionSectionKind.BENEFIT: (
        "benefit",
        "perks",
        "what we offer",
        "compensation",
        "why join",
        "why you'll love",
    ),
}

BULLET_CHARACTERS = "-*" + chr(0x2022) + chr(0x25AA) + chr(0x2013)
BULLET_PREFIX = re.compile(rf"^\s*(?:[{re.escape(BULLET_CHARACTERS)}]|\d+[.)])\s+")
WORD = re.compile(r"[a-z][a-z0-9+#]*(?:[.-][a-z0-9+#]+)*")


@dataclass(frozen=True)
class AnalysedSection:
    kind: DescriptionSectionKind
    content: str


def skill_pattern(skill: str) -> re.Pattern[str]:
    return re.compile(rf"(?<![\w+#.]){re.escape(skill)}(?![\w+#]|\.\w)", re.IGNORECASE)


SKILL_PATTERNS = {skill: skill_pattern(skill) for skill in KNOWN_SKILLS}


def extract_skills(description: str, required_skills: Iterable[str]) -> list[str]:
    first_mention: dict[str, int] = {}
    for skill, pattern in SKILL_PATTERNS.items():
        match = pattern.search(description)
        if match is not None:
            first_mention[skill] = match.start()
    mentioned = sorted(first_mention, key=first_mention.__getitem__)
    return normalize_skills([*required_skills, *mentioned])


def extract_keywords(description: str) -> list[str]:
    body = " ".join(section.content for section in break_down_description(description))
    counts = Counter(word for word in WORD.findall(body.lower()) if is_keyword(word))
    ranked = sorted(counts, key=lambda word: -counts[word])
    return ranked[:MAX_KEYWORDS]


def is_keyword(word: str) -> bool:
    return len(word) >= MIN_KEYWORD_LENGTH and word not in STOPWORDS and not word.isdigit()


def heading_kind(line: str) -> tuple[DescriptionSectionKind, str] | None:
    if BULLET_PREFIX.match(line):
        return None
    heading, separator, inline_content = line.partition(":")
    if len(heading) > MAX_HEADING_LENGTH:
        return None
    comparable = heading.lower().lstrip("#").strip()
    if not separator and len(comparable.split()) > MAX_HEADING_WORDS_WITHOUT_COLON:
        return None
    for kind, phrases in HEADING_PHRASES.items():
        if any(phrase in comparable for phrase in phrases):
            return kind, inline_content.strip()
    return None


def break_down_description(description: str) -> list[AnalysedSection]:
    sections: list[AnalysedSection] = []
    current_kind = DescriptionSectionKind.OVERVIEW
    for raw_line in description.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        heading = heading_kind(line)
        if heading is not None:
            current_kind, line = heading
            if not line:
                continue
        content = BULLET_PREFIX.sub("", line).strip()
        if content:
            sections.append(AnalysedSection(kind=current_kind, content=content))
        if len(sections) == MAX_DESCRIPTION_SECTIONS:
            break
    return sections
