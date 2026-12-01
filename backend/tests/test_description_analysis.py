from smarthire.jobs.models import DescriptionSectionKind
from smarthire.publishing.description_analysis import (
    MAX_KEYWORDS,
    break_down_description,
    extract_keywords,
    extract_skills,
)


def kinds_and_contents(description: str) -> list[tuple[str, str]]:
    return [
        (section.kind.value, section.content) for section in break_down_description(description)
    ]


def test_text_before_any_heading_is_overview() -> None:
    assert kinds_and_contents("We build hiring tools.\nSmall, focused team.") == [
        ("overview", "We build hiring tools."),
        ("overview", "Small, focused team."),
    ]


def test_headings_switch_the_section_kind_and_bullets_are_stripped() -> None:
    description = (
        "## What you'll do\n"
        "1. Own the API\n"
        "• Mentor engineers\n"
        "Qualifications:\n"
        "- Strong Python\n"
        "Perks\n"
        "* Learning budget\n"
    )

    assert kinds_and_contents(description) == [
        ("responsibility", "Own the API"),
        ("responsibility", "Mentor engineers"),
        ("requirement", "Strong Python"),
        ("benefit", "Learning budget"),
    ]


def test_inline_heading_content_is_kept() -> None:
    assert kinds_and_contents("Benefits: health insurance and equity") == [
        ("benefit", "health insurance and equity")
    ]


def test_long_prose_lines_mentioning_heading_words_are_not_headings() -> None:
    description = "Responsibilities:\n- Ship\nThe role requires owning the deployment pipeline"

    sections = break_down_description(description)

    assert [section.kind for section in sections] == [
        DescriptionSectionKind.RESPONSIBILITY,
        DescriptionSectionKind.RESPONSIBILITY,
    ]


def test_extracts_required_skills_first_then_mentioned_skills_in_order() -> None:
    description = "Kubernetes and Go services; some C++ and Node.js; we like PostgreSQL."

    skills = extract_skills(description, ["Python", "kubernetes"])

    assert skills == ["python", "kubernetes", "c++", "node.js", "postgresql"]


def test_skill_matching_respects_word_boundaries() -> None:
    assert extract_skills("We use JavaScript and Reactive streams.", []) == ["javascript"]


def test_keywords_ignore_stopwords_numbers_and_headings() -> None:
    description = "Requirements:\n- Kafka Kafka streaming\n- 2024 the and streaming kafka"

    keywords = extract_keywords(description)

    assert keywords == ["kafka", "streaming"]


def test_keywords_are_capped() -> None:
    description = " ".join(f"keyword{chr(97 + index % 26)}{index}" for index in range(40))

    assert len(extract_keywords(description)) == MAX_KEYWORDS
