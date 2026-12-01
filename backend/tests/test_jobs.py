import asyncio

from httpx import AsyncClient

from tests.api_helpers import create_job, job_payload, register_candidate, register_recruiter

DEFAULT_STAGE_NAMES = ["Applied", "Screening", "Interview", "Offer"]


async def test_creates_draft_job_owned_by_calling_recruiter(client: AsyncClient) -> None:
    rita = await register_recruiter(client)

    response = await client.post(
        "/jobs",
        json=job_payload(status="published", recruiterId="00000000-0000-0000-0000-000000000000"),
        headers=rita.auth_headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "draft"
    assert body["recruiterId"] == rita.id
    assert body["requiredSkills"] == ["python", "postgresql"]
    assert body["publishedAt"] is None


async def test_only_recruiters_can_create_jobs(client: AsyncClient) -> None:
    candidate = await register_candidate(client)

    anonymous = await client.post("/jobs", json=job_payload())
    as_candidate = await client.post("/jobs", json=job_payload(), headers=candidate.auth_headers)

    assert anonymous.status_code == 401
    assert as_candidate.status_code == 403


async def test_assigns_default_hiring_stages(client: AsyncClient) -> None:
    rita = await register_recruiter(client)

    job = await create_job(client, rita)

    assert [stage["name"] for stage in job["hiringStages"]] == DEFAULT_STAGE_NAMES
    assert [stage["position"] for stage in job["hiringStages"]] == [1, 2, 3, 4]
    assert [stage["isInterviewStage"] for stage in job["hiringStages"]] == [
        False,
        False,
        True,
        False,
    ]


async def test_accepts_custom_hiring_stages(client: AsyncClient) -> None:
    rita = await register_recruiter(client)

    job = await create_job(
        client,
        rita,
        hiringStages=[
            {"name": " Applied "},
            {"name": "Technical Interview", "isInterviewStage": True},
            {"name": "Offer"},
        ],
    )

    assert [stage["name"] for stage in job["hiringStages"]] == [
        "Applied",
        "Technical Interview",
        "Offer",
    ]


async def test_rejects_duplicate_or_empty_hiring_stages(client: AsyncClient) -> None:
    rita = await register_recruiter(client)

    duplicate = await client.post(
        "/jobs",
        json=job_payload(hiringStages=[{"name": "Offer"}, {"name": "offer"}]),
        headers=rita.auth_headers,
    )
    empty = await client.post("/jobs", json=job_payload(hiringStages=[]), headers=rita.auth_headers)

    assert duplicate.status_code == 422
    assert "hiringStages" in duplicate.json()["error"]["details"]
    assert empty.status_code == 422


async def test_replaces_stages_of_a_draft_but_not_after_publishing(client: AsyncClient) -> None:
    rita = await register_recruiter(client)
    job = await create_job(client, rita)

    replaced = await client.put(
        f"/jobs/{job['id']}/hiring-stages",
        json={"hiringStages": [{"name": "Applied"}, {"name": "Offer"}]},
        headers=rita.auth_headers,
    )
    await client.post(f"/jobs/{job['id']}/publish", headers=rita.auth_headers)
    after_publish = await client.put(
        f"/jobs/{job['id']}/hiring-stages",
        json={"hiringStages": [{"name": "Applied"}]},
        headers=rita.auth_headers,
    )

    assert replaced.status_code == 200
    assert [stage["name"] for stage in replaced.json()["hiringStages"]] == ["Applied", "Offer"]
    assert after_publish.status_code == 409
    assert after_publish.json()["error"]["code"] == "CONFLICT_STATE"


async def test_moves_job_through_its_lifecycle(client: AsyncClient) -> None:
    rita = await register_recruiter(client)
    job = await create_job(client, rita)
    job_url = f"/jobs/{job['id']}"

    published = await client.post(f"{job_url}/publish", headers=rita.auth_headers)
    published_again = await client.post(f"{job_url}/publish", headers=rita.auth_headers)
    closed = await client.post(f"{job_url}/close", headers=rita.auth_headers)
    update_while_closed = await client.patch(
        job_url, json={"title": "New title"}, headers=rita.auth_headers
    )
    reopened = await client.post(f"{job_url}/reopen", headers=rita.auth_headers)

    assert published.status_code == 202
    assert published.json()["status"] == "published"
    assert published.json()["publishedAt"] is not None
    assert published_again.status_code == 409
    assert closed.json()["status"] == "closed"
    assert update_while_closed.status_code == 409
    assert reopened.json()["status"] == "draft"
    assert reopened.json()["publishedAt"] is None


async def test_exactly_one_of_two_concurrent_publishes_wins(client: AsyncClient) -> None:
    rita = await register_recruiter(client)
    job = await create_job(client, rita)

    responses = await asyncio.gather(
        client.post(f"/jobs/{job['id']}/publish", headers=rita.auth_headers),
        client.post(f"/jobs/{job['id']}/publish", headers=rita.auth_headers),
    )

    assert sorted(response.status_code for response in responses) == [202, 409]


async def test_updates_job_fields(client: AsyncClient) -> None:
    rita = await register_recruiter(client)
    job = await create_job(client, rita, maxApplications=10)

    response = await client.patch(
        f"/jobs/{job['id']}",
        json={"title": "Staff Engineer", "requiredSkills": ["Go"], "maxApplications": None},
        headers=rita.auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["title"] == "Staff Engineer"
    assert response.json()["requiredSkills"] == ["go"]
    assert response.json()["maxApplications"] is None
    assert response.json()["updatedAt"] > job["updatedAt"]


async def test_other_recruiters_cannot_see_drafts_or_change_published_jobs(
    client: AsyncClient,
) -> None:
    rita = await register_recruiter(client, email="rita@example.com")
    sam = await register_recruiter(client, email="sam@example.com")
    draft = await create_job(client, rita, title="Draft role")
    published = await create_job(client, rita, title="Published role")
    await client.post(f"/jobs/{published['id']}/publish", headers=rita.auth_headers)

    draft_view = await client.get(f"/jobs/{draft['id']}", headers=sam.auth_headers)
    draft_publish = await client.post(f"/jobs/{draft['id']}/publish", headers=sam.auth_headers)
    published_close = await client.post(f"/jobs/{published['id']}/close", headers=sam.auth_headers)
    published_delete = await client.delete(f"/jobs/{published['id']}", headers=sam.auth_headers)

    assert draft_view.status_code == 404
    assert draft_publish.status_code == 404
    assert published_close.status_code == 403
    assert published_delete.status_code == 403


async def test_browsing_shows_published_jobs_and_own_drafts(client: AsyncClient) -> None:
    rita = await register_recruiter(client, email="rita@example.com")
    sam = await register_recruiter(client, email="sam@example.com")
    candidate = await register_candidate(client)
    rita_draft = await create_job(client, rita, title="Rita draft")
    rita_live = await create_job(client, rita, title="Rita live")
    await client.post(f"/jobs/{rita_live['id']}/publish", headers=rita.auth_headers)
    await create_job(client, sam, title="Sam draft")

    def titles(response_json: dict[str, list[dict[str, str]]]) -> set[str]:
        return {item["title"] for item in response_json["items"]}

    anonymous = await client.get("/jobs")
    as_candidate = await client.get("/jobs", headers=candidate.auth_headers)
    as_rita = await client.get("/jobs", headers=rita.auth_headers)
    rita_drafts = await client.get("/jobs", params={"status": "draft"}, headers=rita.auth_headers)

    assert titles(anonymous.json()) == {"Rita live"}
    assert titles(as_candidate.json()) == {"Rita live"}
    assert titles(as_rita.json()) == {"Rita draft", "Rita live"}
    assert [item["id"] for item in rita_drafts.json()["items"]] == [rita_draft["id"]]


async def test_filters_jobs_by_skill_title_and_recruiter(client: AsyncClient) -> None:
    rita = await register_recruiter(client, email="rita@example.com")
    sam = await register_recruiter(client, email="sam@example.com")
    for owner, title, skills in (
        (rita, "Backend Engineer", ["python"]),
        (rita, "100% Remote Designer", ["figma"]),
        (sam, "Data Engineer", ["python", "sql"]),
    ):
        job = await create_job(client, owner, title=title, requiredSkills=skills)
        await client.post(f"/jobs/{job['id']}/publish", headers=owner.auth_headers)

    by_skill = await client.get("/jobs", params={"skill": "Python"})
    by_title = await client.get("/jobs", params={"title": "100%"})
    by_recruiter = await client.get("/jobs", params={"recruiterId": sam.id, "status": ""})

    assert by_skill.json()["total"] == 2
    assert [item["title"] for item in by_title.json()["items"]] == ["100% Remote Designer"]
    assert [item["title"] for item in by_recruiter.json()["items"]] == ["Data Engineer"]


async def test_paginates_with_capped_page_size(client: AsyncClient) -> None:
    rita = await register_recruiter(client)
    for index in range(3):
        await create_job(client, rita, title=f"Role {index}")

    first_page = await client.get(
        "/jobs", params={"limit": 2, "offset": 0}, headers=rita.auth_headers
    )
    capped = await client.get("/jobs", params={"limit": 5000}, headers=rita.auth_headers)
    invalid = await client.get("/jobs", params={"limit": 0})

    assert first_page.json()["total"] == 3
    assert len(first_page.json()["items"]) == 2
    assert first_page.json()["items"][0]["title"] == "Role 2"
    assert capped.json()["limit"] == 100
    assert invalid.status_code == 422


async def test_rejects_unknown_status_filter_and_non_uuid_id(client: AsyncClient) -> None:
    unknown_status = await client.get("/jobs", params={"status": "publishd"})
    non_uuid = await client.get("/jobs/not-a-uuid")

    assert unknown_status.status_code == 422
    assert "status" in unknown_status.json()["error"]["details"]
    assert non_uuid.status_code == 422


async def test_deletes_job_with_its_hiring_stages(client: AsyncClient) -> None:
    rita = await register_recruiter(client)
    job = await create_job(client, rita)

    deleted = await client.delete(f"/jobs/{job['id']}", headers=rita.auth_headers)
    lookup = await client.get(f"/jobs/{job['id']}", headers=rita.auth_headers)

    assert deleted.status_code == 204
    assert lookup.status_code == 404
