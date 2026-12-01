import os
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from smarthire.config import get_settings
from smarthire.database import dispose_engine, get_engine
from smarthire.main import create_app
from smarthire.publishing.starter import get_publication_starter
from tests.publication_helpers import FakePublicationStarter

BACKEND_DIRECTORY = Path(__file__).resolve().parent.parent
REQUIRED_TEST_DATABASE_SUFFIX = "_test"
TEST_JWT_SECRET_KEY = "test-only-secret-key-that-is-long-enough-for-hs256"
TABLES_TO_RESET = (
    "application_idempotency_keys",
    "application_stage_changes",
    "applications",
    "job_description_sections",
    "job_hiring_stages",
    "jobs",
    "recruiters",
    "candidates",
    "user_accounts",
)


def pytest_configure(config: pytest.Config) -> None:
    os.environ.setdefault("DB_NAME", "smarthire_test")
    os.environ.setdefault("APP_ENV", "test")
    os.environ.setdefault("LOG_LEVEL", "WARNING")
    os.environ.setdefault("JWT_SECRET_KEY", TEST_JWT_SECRET_KEY)


def assert_connected_to_test_database() -> None:
    database_name = get_settings().db_name
    if not database_name.endswith(REQUIRED_TEST_DATABASE_SUFFIX):
        raise RuntimeError(
            f'Refusing to run tests against "{database_name}": tests delete every row, '
            f'so DB_NAME must end with "{REQUIRED_TEST_DATABASE_SUFFIX}"'
        )


@pytest.fixture(scope="session", autouse=True)
def migrated_test_database() -> Iterator[None]:
    assert_connected_to_test_database()
    alembic_config = Config(str(BACKEND_DIRECTORY / "alembic.ini"))
    command.upgrade(alembic_config, "head")
    yield


@pytest.fixture(scope="session")
async def database_engine_lifecycle() -> AsyncIterator[None]:
    yield
    await dispose_engine()


@pytest.fixture(autouse=True)
async def empty_tables(database_engine_lifecycle: None) -> None:
    async with get_engine().begin() as connection:
        await connection.execute(
            text(f"TRUNCATE TABLE {', '.join(TABLES_TO_RESET)} RESTART IDENTITY CASCADE")
        )


@pytest.fixture
def publication_starter() -> FakePublicationStarter:
    return FakePublicationStarter()


@pytest.fixture
async def client(publication_starter: FakePublicationStarter) -> AsyncIterator[AsyncClient]:
    app = create_app()
    app.dependency_overrides[get_publication_starter] = lambda: publication_starter
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://smarthire.test") as api_client:
        yield api_client
