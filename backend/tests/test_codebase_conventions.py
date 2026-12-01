import ast
import io
import re
import tokenize
from pathlib import Path

import pytest

BACKEND_DIRECTORY = Path(__file__).resolve().parent.parent
REPOSITORY_DIRECTORY = BACKEND_DIRECTORY.parent
SOURCE_DIRECTORIES = ("smarthire", "tests", "scripts", "migrations")
PYTHON_SOURCE_FILES = sorted(
    path
    for directory in SOURCE_DIRECTORIES
    for path in (BACKEND_DIRECTORY / directory).rglob("*.py")
)
WEEK_WORDING = re.compile(r"\bweek(ly)?\s*\d*\b", re.IGNORECASE)
FILES_ALLOWED_TO_MENTION_WEEKS = {"SmartHire_Knowledge_Base.md"}


def relative_name(path: Path) -> str:
    return str(path.relative_to(BACKEND_DIRECTORY))


@pytest.mark.parametrize("source_file", PYTHON_SOURCE_FILES, ids=relative_name)
def test_source_has_no_comments(source_file: Path) -> None:
    source = source_file.read_text(encoding="utf-8")
    comment_lines = [
        token.start[0]
        for token in tokenize.generate_tokens(io.StringIO(source).readline)
        if token.type == tokenize.COMMENT
    ]

    assert comment_lines == [], f"comments found on lines {comment_lines}"


@pytest.mark.parametrize("source_file", PYTHON_SOURCE_FILES, ids=relative_name)
def test_source_has_no_docstrings(source_file: Path) -> None:
    tree = ast.parse(source_file.read_text(encoding="utf-8"))
    documented = [
        getattr(node, "name", "module")
        for node in ast.walk(tree)
        if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef)
        and ast.get_docstring(node) is not None
    ]

    assert documented == [], f"docstrings found on {documented}"


def test_nothing_refers_to_weeks_instead_of_parts() -> None:
    candidate_files = [
        *PYTHON_SOURCE_FILES,
        *REPOSITORY_DIRECTORY.glob("*.md"),
        *BACKEND_DIRECTORY.glob("*.toml"),
        *BACKEND_DIRECTORY.glob("*.ini"),
        REPOSITORY_DIRECTORY / "docker-compose.yml",
    ]
    offenders = [
        path.name
        for path in candidate_files
        if path.name not in FILES_ALLOWED_TO_MENTION_WEEKS
        and path.is_file()
        and WEEK_WORDING.search(path.read_text(encoding="utf-8"))
    ]

    assert offenders == []
