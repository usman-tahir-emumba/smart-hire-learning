from httpx import AsyncClient

from smarthire.publishing.activities import finalize_publication
from smarthire.publishing.contracts import JobPublication, PublicationAnalysis, SkillsAndKeywords
from tests.api_helpers import create_job, register_candidate, register_recruiter
from tests.publication_helpers import FakePublicationStarter, run_publication_steps

STRUCTURED_DESCRIPTION = """Join the platform team building SmartHire on FastAPI.

Responsibilities:
- Design Kafka consumers
- Run Docker images in production

Requirements: Python and PostgreSQL
* 3+ years with SQL

What we offer
- Remote work
"""


async def test_publishing_hands_the_job_to_the_pipeline_and_reports_processing(
    client: AsyncClient, publication_starter: FakePublicationStarter
) -> None:
    publication_starter.completes_immediately = False
    rita = await register_recruiter(client)
    job = await create_job(client, rita)

    response = await client.post(f"/jobs/{job['id']}/publish", headers=rita.auth_headers)

    assert response.status_code == 202
    assert response.json()["status"] == "processing"
    assert response.json()["publishedAt"] is None
    assert publication_starter.started == [JobPublication(job_id=job["id"], attempt=1)]


async def test_processing_jobs_are_hidden_from_browsing_and_closed_to_edits(
    client: AsyncClient, publication_starter: FakePublicationStarter
) -> None:
    publication_starter.completes_immediately = False
    rita = await register_recruiter(client)
    ada = await register_candidate(client, experienceYears=10)
    job = await create_job(client, rita)
    await client.post(f"/jobs/{job['id']}/publish", headers=rita.auth_headers)

    anonymous = await client.get(f"/jobs/{job['id']}")
    owner = await client.get(f"/jobs/{job['id']}", headers=rita.auth_headers)
    edit = await client.patch(
        f"/jobs/{job['id']}", json={"title": "Changed"}, headers=rita.auth_headers
    )
    publish_again = await client.post(f"/jobs/{job['id']}/publish", headers=rita.auth_headers)
    application = await client.post(
        "/applications", json={"jobId": job["id"]}, headers=ada.auth_headers
    )

    assert anonymous.status_code == 404
    assert owner.json()["status"] == "processing"
    assert edit.status_code == 409
    assert publish_again.status_code == 409
    assert application.status_code == 404


async def test_completed_pipeline_publishes_the_job_with_its_analysis(
    client: AsyncClient, publication_starter: FakePublicationStarter
) -> None:
    publication_starter.completes_immediately = False
    rita = await register_recruiter(client)
    job = await create_job(
        client, rita, description=STRUCTURED_DESCRIPTION, requiredSkills=["Communication"]
    )
    await client.post(f"/jobs/{job['id']}/publish", headers=rita.auth_headers)

    finalized = await run_publication_steps(publication_starter.started[0])
    published = (await client.get(f"/jobs/{job['id']}")).json()

    assert finalized is True
    assert published["status"] == "published"
    assert published["publishedAt"] is not None
    assert published["publicationError"] is None
    assert published["extractedSkills"] == [
        "communication",
        "fastapi",
        "kafka",
        "docker",
        "python",
        "postgresql",
        "sql",
    ]
    assert "kafka" in published["keywords"]
    assert [
        (section["kind"], section["content"]) for section in published["descriptionSections"]
    ] == [
        ("overview", "Join the platform team building SmartHire on FastAPI."),
        ("responsibility", "Design Kafka consumers"),
        ("responsibility", "Run Docker images in production"),
        ("requirement", "Python and PostgreSQL"),
        ("requirement", "3+ years with SQL"),
        ("benefit", "Remote work"),
    ]
    assert [section["position"] for section in published["descriptionSections"]] == [
        1,
        2,
        3,
        4,
        5,
        6,
    ]


async def test_closing_a_processing_job_wins_over_the_pipeline(
    client: AsyncClient, publication_starter: FakePublicationStarter
) -> None:
    publication_starter.completes_immediately = False
    rita = await register_recruiter(client)
    job = await create_job(client, rita)
    await client.post(f"/jobs/{job['id']}/publish", headers=rita.auth_headers)

    closed = await client.post(f"/jobs/{job['id']}/close", headers=rita.auth_headers)
    finalized = await run_publication_steps(publication_starter.started[0])
    after = await client.get(f"/jobs/{job['id']}", headers=rita.auth_headers)

    assert closed.json()["status"] == "closed"
    assert finalized is False
    assert after.json()["status"] == "closed"
    assert after.json()["publishedAt"] is None


async def test_only_the_current_attempt_finalizes_and_finalizing_is_idempotent(
    client: AsyncClient, publication_starter: FakePublicationStarter
) -> None:
    publication_starter.completes_immediately = False
    rita = await register_recruiter(client)
    job = await create_job(client, rita)
    await client.post(f"/jobs/{job['id']}/publish", headers=rita.auth_headers)
    await client.post(f"/jobs/{job['id']}/close", headers=rita.auth_headers)
    await client.post(f"/jobs/{job['id']}/reopen", headers=rita.auth_headers)
    await client.post(f"/jobs/{job['id']}/publish", headers=rita.auth_headers)
    first_attempt, second_attempt = publication_starter.started

    stale = await run_publication_steps(first_attempt)
    current = await run_publication_steps(second_attempt)
    finalize_retried_after_success = await finalize_publication(
        PublicationAnalysis(
            publication=second_attempt,
            skills_and_keywords=SkillsAndKeywords(skills=[], keywords=[]),
            sections=[],
        )
    )
    after_retry = (await client.get(f"/jobs/{job['id']}")).json()

    assert second_attempt.attempt == 2
    assert stale is False
    assert current is True
    assert finalize_retried_after_success is True
    assert after_retry["status"] == "published"
    assert after_retry["keywords"] != []


async def test_unreachable_pipeline_marks_the_job_failed_and_it_can_be_retried(
    client: AsyncClient, publication_starter: FakePublicationStarter
) -> None:
    rita = await register_recruiter(client)
    job = await create_job(client, rita)
    publication_starter.unavailable = True

    unavailable = await client.post(f"/jobs/{job['id']}/publish", headers=rita.auth_headers)
    failed = (await client.get(f"/jobs/{job['id']}", headers=rita.auth_headers)).json()
    edited = await client.patch(
        f"/jobs/{job['id']}", json={"title": "Edited while failed"}, headers=rita.auth_headers
    )
    publication_starter.unavailable = False
    retried = await client.post(f"/jobs/{job['id']}/publish", headers=rita.auth_headers)

    assert unavailable.status_code == 503
    assert unavailable.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
    assert failed["status"] == "failed"
    assert "unavailable" in failed["publicationError"]
    assert edited.status_code == 200
    assert retried.status_code == 202
    assert retried.json()["status"] == "published"
    assert retried.json()["publicationError"] is None
    assert publication_starter.started[-1].attempt == 2
