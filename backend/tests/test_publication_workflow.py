import asyncio
import uuid
from collections.abc import AsyncIterator
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from temporalio import activity
from temporalio.client import Client
from temporalio.exceptions import ApplicationError
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Worker

from smarthire.config import get_settings
from smarthire.main import create_app
from smarthire.publishing.activities import (
    PUBLICATION_ACTIVITIES,
    break_down_job_description,
)
from smarthire.publishing.contracts import (
    DescriptionSectionData,
    JobContent,
    JobPublication,
    PublicationOutcome,
)
from smarthire.publishing.starter import (
    PublicationStartError,
    TemporalPublicationStarter,
    get_publication_starter,
)
from smarthire.publishing.worker import build_publication_worker
from smarthire.publishing.workflow import PublishJobWorkflow
from tests.api_helpers import create_job, register_recruiter
from tests.publication_helpers import FakePublicationStarter

PUBLICATION_POLL_ATTEMPTS = 100
PUBLICATION_POLL_INTERVAL_SECONDS = 0.1


@pytest.fixture(scope="session")
async def temporal_environment() -> AsyncIterator[WorkflowEnvironment]:
    async with await WorkflowEnvironment.start_local() as environment:
        yield environment


@pytest.fixture
def task_queue() -> str:
    return f"job-publication-test-{uuid.uuid4()}"


@activity.defn(name=break_down_job_description.__name__)
async def failing_description_breakdown(content: JobContent) -> list[DescriptionSectionData]:
    raise ApplicationError("description parser crashed", non_retryable=True)


async def processing_job(
    client: AsyncClient, publication_starter: FakePublicationStarter
) -> tuple[Any, JobPublication]:
    publication_starter.completes_immediately = False
    rita = await register_recruiter(client)
    job = await create_job(client, rita, description="Responsibilities:\n- Build Kafka pipelines")
    response = await client.post(f"/jobs/{job['id']}/publish", headers=rita.auth_headers)
    assert response.json()["status"] == "processing"
    return rita, publication_starter.started[0]


async def run_workflow(
    temporal_client: Client, worker: Worker, publication: JobPublication, task_queue: str
) -> PublicationOutcome:
    async with worker:
        return await temporal_client.execute_workflow(
            PublishJobWorkflow.run,
            publication,
            id=publication.workflow_id,
            task_queue=task_queue,
        )


async def test_workflow_publishes_the_job_after_every_step_succeeds(
    client: AsyncClient,
    publication_starter: FakePublicationStarter,
    temporal_environment: WorkflowEnvironment,
    task_queue: str,
) -> None:
    rita, publication = await processing_job(client, publication_starter)
    worker = build_publication_worker(temporal_environment.client, task_queue)

    outcome = await run_workflow(temporal_environment.client, worker, publication, task_queue)
    job = (await client.get(f"/jobs/{publication.job_id}", headers=rita.auth_headers)).json()

    assert outcome is PublicationOutcome.PUBLISHED
    assert job["status"] == "published"
    assert job["extractedSkills"] == ["python", "postgresql", "kafka"]
    assert job["descriptionSections"] == [
        {"position": 1, "kind": "responsibility", "content": "Build Kafka pipelines"}
    ]


async def test_workflow_marks_the_job_failed_when_a_step_fails(
    client: AsyncClient,
    publication_starter: FakePublicationStarter,
    temporal_environment: WorkflowEnvironment,
    task_queue: str,
) -> None:
    rita, publication = await processing_job(client, publication_starter)
    activities = [
        failing_description_breakdown if candidate is break_down_job_description else candidate
        for candidate in PUBLICATION_ACTIVITIES
    ]
    worker = Worker(
        temporal_environment.client,
        task_queue=task_queue,
        workflows=[PublishJobWorkflow],
        activities=activities,
    )

    outcome = await run_workflow(temporal_environment.client, worker, publication, task_queue)
    job = (await client.get(f"/jobs/{publication.job_id}", headers=rita.auth_headers)).json()

    assert outcome is PublicationOutcome.FAILED
    assert job["status"] == "failed"
    assert job["publishedAt"] is None
    assert job["descriptionSections"] == []
    assert "break_down_job_description" in job["publicationError"]
    assert "description parser crashed" in job["publicationError"]


async def test_workflow_stops_when_the_job_was_closed_before_it_ran(
    client: AsyncClient,
    publication_starter: FakePublicationStarter,
    temporal_environment: WorkflowEnvironment,
    task_queue: str,
) -> None:
    rita, publication = await processing_job(client, publication_starter)
    await client.post(f"/jobs/{publication.job_id}/close", headers=rita.auth_headers)
    worker = build_publication_worker(temporal_environment.client, task_queue)

    outcome = await run_workflow(temporal_environment.client, worker, publication, task_queue)

    assert outcome is PublicationOutcome.SUPERSEDED


async def test_publish_endpoint_drives_the_real_workflow_to_published(
    temporal_environment: WorkflowEnvironment, task_queue: str
) -> None:
    settings = get_settings().model_copy(update={"job_publication_task_queue": task_queue})
    starter = TemporalPublicationStarter(settings, client=temporal_environment.client)
    app = create_app()
    app.dependency_overrides[get_publication_starter] = lambda: starter
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    worker = build_publication_worker(temporal_environment.client, task_queue)

    async with worker, AsyncClient(transport=transport, base_url="http://smarthire.test") as api:
        rita = await register_recruiter(api)
        job = await create_job(api, rita)
        accepted = await api.post(f"/jobs/{job['id']}/publish", headers=rita.auth_headers)
        status = accepted.json()["status"]
        for _ in range(PUBLICATION_POLL_ATTEMPTS):
            if status != "processing":
                break
            await asyncio.sleep(PUBLICATION_POLL_INTERVAL_SECONDS)
            status = (await api.get(f"/jobs/{job['id']}")).json()["status"]

    assert accepted.status_code == 202
    assert status == "published"


async def test_starter_reports_an_unreachable_temporal_server() -> None:
    settings = get_settings().model_copy(
        update={"temporal_address": "127.0.0.1:1", "temporal_connect_timeout_seconds": 2.0}
    )
    starter = TemporalPublicationStarter(settings)

    with pytest.raises(PublicationStartError):
        await starter.start(JobPublication(job_id=str(uuid.uuid4()), attempt=1))
