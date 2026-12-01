import asyncio
from typing import Any

import pytest
from httpx import AsyncClient

from smarthire.config import get_settings
from tests.api_helpers import (
    RegisteredUser,
    apply_to_job,
    create_job,
    create_published_job,
    publish_job,
    register_candidate,
    register_recruiter,
)

EXPERIENCED = {"experienceYears": 6}


async def experienced_candidate(
    client: AsyncClient, email: str = "ada@example.com"
) -> RegisteredUser:
    return await register_candidate(client, email=email, **EXPERIENCED)


async def submitted(
    client: AsyncClient, candidate: RegisteredUser, job_id: str, **body: Any
) -> dict[str, Any]:
    response = await apply_to_job(client, candidate, job_id, **body)
    assert response.status_code == 201, response.text
    application: dict[str, Any] = response.json()
    return application


def stage_names(application: dict[str, Any]) -> list[tuple[str | None, str, str]]:
    return [
        (
            change["fromStage"]["name"] if change["fromStage"] else None,
            change["toStage"]["name"],
            change["status"],
        )
        for change in application["stageHistory"]
    ]


async def test_candidate_applies_and_enters_the_first_hiring_stage(client: AsyncClient) -> None:
    rita = await register_recruiter(client)
    ada = await experienced_candidate(client)
    job = await create_published_job(client, rita)

    response = await apply_to_job(client, ada, job["id"], coverLetter="  I love queues.  ")

    assert response.status_code == 201
    application = response.json()
    assert application["jobId"] == job["id"]
    assert application["candidateId"] == ada.id
    assert application["status"] == "active"
    assert application["currentStage"] == {
        "position": 1,
        "name": "Applied",
        "isInterviewStage": False,
    }
    assert application["coverLetter"] == "I love queues."
    assert application["decidedAt"] is None
    assert stage_names(application) == [(None, "Applied", "active")]
    assert "Idempotent-Replayed" not in response.headers


async def test_only_signed_in_candidates_can_apply(client: AsyncClient) -> None:
    rita = await register_recruiter(client)
    job = await create_published_job(client, rita)

    anonymous = await client.post("/applications", json={"jobId": job["id"]})
    as_recruiter = await apply_to_job(client, rita, job["id"])

    assert anonymous.status_code == 401
    assert as_recruiter.status_code == 403


async def test_only_published_jobs_accept_applications(client: AsyncClient) -> None:
    rita = await register_recruiter(client)
    ada = await experienced_candidate(client)
    draft = await create_job(client, rita)
    closed = await create_published_job(client, rita, title="Closed role")
    await client.post(f"/jobs/{closed['id']}/close", headers=rita.auth_headers)

    to_draft = await apply_to_job(client, ada, draft["id"])
    to_closed = await apply_to_job(client, ada, closed["id"])
    to_unknown = await apply_to_job(client, ada, "00000000-0000-0000-0000-000000000000")
    not_a_uuid = await apply_to_job(client, ada, "not-a-uuid")

    assert [to_draft.status_code, to_closed.status_code, to_unknown.status_code] == [404] * 3
    assert to_draft.json()["error"]["code"] == "NOT_FOUND"
    assert not_a_uuid.status_code == 422


async def test_rejects_a_second_application_to_the_same_job(client: AsyncClient) -> None:
    rita = await register_recruiter(client)
    ada = await experienced_candidate(client)
    job = await create_published_job(client, rita)
    first = await submitted(client, ada, job["id"])
    await client.post(f"/applications/{first['id']}/withdraw", headers=ada.auth_headers)

    second = await apply_to_job(client, ada, job["id"])

    assert second.status_code == 409
    assert second.json()["error"]["code"] == "DUPLICATE_APPLICATION"


async def test_exactly_one_of_two_concurrent_duplicate_applications_wins(
    client: AsyncClient,
) -> None:
    rita = await register_recruiter(client)
    ada = await experienced_candidate(client)
    job = await create_published_job(client, rita)

    responses = await asyncio.gather(
        apply_to_job(client, ada, job["id"]), apply_to_job(client, ada, job["id"])
    )

    assert sorted(response.status_code for response in responses) == [201, 409]


async def test_retry_with_the_same_idempotency_key_returns_the_original_application(
    client: AsyncClient,
) -> None:
    rita = await register_recruiter(client)
    ada = await experienced_candidate(client)
    job = await create_published_job(client, rita)

    first = await apply_to_job(client, ada, job["id"], idempotency_key="submit-1")
    retry = await apply_to_job(client, ada, job["id"], idempotency_key="submit-1")
    without_key = await apply_to_job(client, ada, job["id"])

    assert first.status_code == 201
    assert retry.status_code == 201
    assert retry.json()["id"] == first.json()["id"]
    assert retry.headers["Idempotent-Replayed"] == "true"
    assert without_key.status_code == 409


async def test_concurrent_retries_with_one_idempotency_key_create_one_application(
    client: AsyncClient,
) -> None:
    rita = await register_recruiter(client)
    ada = await experienced_candidate(client)
    job = await create_published_job(client, rita)

    responses = await asyncio.gather(
        *(apply_to_job(client, ada, job["id"], idempotency_key="burst") for _ in range(3))
    )

    assert [response.status_code for response in responses] == [201, 201, 201]
    assert len({response.json()["id"] for response in responses}) == 1
    listed = await client.get("/applications", headers=ada.auth_headers)
    assert listed.json()["total"] == 1


async def test_rejects_reusing_an_idempotency_key_for_a_different_request(
    client: AsyncClient,
) -> None:
    rita = await register_recruiter(client)
    ada = await experienced_candidate(client)
    backend = await create_published_job(client, rita, title="Backend")
    frontend = await create_published_job(client, rita, title="Frontend")
    await submitted(client, ada, backend["id"])
    await apply_to_job(client, ada, frontend["id"], idempotency_key="key-1")

    reused = await apply_to_job(client, ada, backend["id"], idempotency_key="key-1")
    too_long = await apply_to_job(client, ada, backend["id"], idempotency_key="k" * 256)

    assert reused.status_code == 422
    assert reused.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"
    assert too_long.status_code == 422
    assert "Idempotency-Key" in too_long.json()["error"]["details"]


async def test_idempotency_keys_are_scoped_to_the_candidate(client: AsyncClient) -> None:
    rita = await register_recruiter(client)
    ada = await experienced_candidate(client)
    grace = await experienced_candidate(client, email="grace@example.com")
    job = await create_published_job(client, rita)

    ada_application = await apply_to_job(client, ada, job["id"], idempotency_key="same")
    grace_application = await apply_to_job(client, grace, job["id"], idempotency_key="same")

    assert grace_application.status_code == 201
    assert grace_application.json()["id"] != ada_application.json()["id"]


async def test_requires_the_minimum_experience_of_the_job(client: AsyncClient) -> None:
    rita = await register_recruiter(client)
    junior = await register_candidate(client, experienceYears=2)
    job = await create_published_job(client, rita, minExperience=5)

    response = await apply_to_job(client, junior, job["id"])

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "NOT_ELIGIBLE"
    assert "at least 5 years" in error["message"]
    assert error["details"] == {"experienceYears": ["must be at least 5"]}


async def test_enforces_the_job_application_limit_counting_only_live_applications(
    client: AsyncClient,
) -> None:
    rita = await register_recruiter(client)
    ada = await experienced_candidate(client)
    grace = await experienced_candidate(client, email="grace@example.com")
    job = await create_published_job(client, rita, maxApplications=1)
    ada_application = await submitted(client, ada, job["id"])

    while_full = await apply_to_job(client, grace, job["id"])
    await client.post(f"/applications/{ada_application['id']}/withdraw", headers=ada.auth_headers)
    after_withdrawal = await apply_to_job(client, grace, job["id"])

    assert while_full.status_code == 409
    assert while_full.json()["error"]["code"] == "APPLICATION_LIMIT_REACHED"
    assert after_withdrawal.status_code == 201


async def test_concurrent_applications_never_exceed_the_job_limit(client: AsyncClient) -> None:
    rita = await register_recruiter(client)
    job = await create_published_job(client, rita, maxApplications=2)
    candidates = [
        await experienced_candidate(client, email=f"candidate{index}@example.com")
        for index in range(5)
    ]

    responses = await asyncio.gather(
        *(apply_to_job(client, candidate, job["id"]) for candidate in candidates)
    )

    assert sorted(response.status_code for response in responses) == [201, 201, 409, 409, 409]


async def test_caps_active_applications_per_candidate(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "max_active_applications_per_candidate", 2)
    rita = await register_recruiter(client)
    ada = await experienced_candidate(client)
    jobs = [await create_published_job(client, rita, title=f"Role {index}") for index in range(3)]
    first = await submitted(client, ada, jobs[0]["id"])
    await submitted(client, ada, jobs[1]["id"])

    over_cap = await apply_to_job(client, ada, jobs[2]["id"])
    await client.post(f"/applications/{first['id']}/withdraw", headers=ada.auth_headers)
    after_withdrawal = await apply_to_job(client, ada, jobs[2]["id"])

    assert over_cap.status_code == 409
    assert over_cap.json()["error"]["code"] == "APPLICATION_LIMIT_REACHED"
    assert after_withdrawal.status_code == 201


async def test_recruiter_moves_an_application_through_the_hiring_stages(
    client: AsyncClient,
) -> None:
    rita = await register_recruiter(client)
    ada = await experienced_candidate(client)
    job = await create_published_job(
        client,
        rita,
        hiringStages=[
            {"name": "Applied"},
            {"name": "Interview", "isInterviewStage": True},
            {"name": "Offer"},
        ],
    )
    application = await submitted(client, ada, job["id"])
    url = f"/applications/{application['id']}"

    to_interview = await client.post(f"{url}/advance", headers=rita.auth_headers)
    to_offer = await client.post(f"{url}/advance", headers=rita.auth_headers)
    past_final = await client.post(f"{url}/advance", headers=rita.auth_headers)
    hired = await client.post(f"{url}/hire", headers=rita.auth_headers)
    rejected_after_hire = await client.post(f"{url}/reject", headers=rita.auth_headers)

    assert to_interview.json()["currentStage"]["name"] == "Interview"
    assert to_interview.json()["currentStage"]["isInterviewStage"] is True
    assert to_offer.json()["currentStage"]["name"] == "Offer"
    assert past_final.status_code == 409
    assert past_final.json()["error"]["code"] == "CONFLICT_STATE"
    assert hired.status_code == 200
    assert hired.json()["status"] == "hired"
    assert hired.json()["decidedAt"] is not None
    assert stage_names(hired.json()) == [
        (None, "Applied", "active"),
        ("Applied", "Interview", "active"),
        ("Interview", "Offer", "active"),
        ("Offer", "Offer", "hired"),
    ]
    assert rejected_after_hire.status_code == 409


async def test_recruiter_rejects_with_or_without_a_reason(client: AsyncClient) -> None:
    rita = await register_recruiter(client)
    ada = await experienced_candidate(client)
    grace = await experienced_candidate(client, email="grace@example.com")
    job = await create_published_job(client, rita)
    ada_application = await submitted(client, ada, job["id"])
    grace_application = await submitted(client, grace, job["id"])

    with_reason = await client.post(
        f"/applications/{ada_application['id']}/reject",
        json={"reason": "  Looking for more Kafka experience  "},
        headers=rita.auth_headers,
    )
    without_reason = await client.post(
        f"/applications/{grace_application['id']}/reject", headers=rita.auth_headers
    )

    assert with_reason.json()["status"] == "rejected"
    assert with_reason.json()["rejectionReason"] == "Looking for more Kafka experience"
    assert with_reason.json()["stageHistory"][-1]["reason"] == "Looking for more Kafka experience"
    assert with_reason.json()["decidedAt"] is not None
    assert without_reason.status_code == 200
    assert without_reason.json()["rejectionReason"] is None


async def test_candidate_withdraws_only_their_own_active_application(
    client: AsyncClient,
) -> None:
    rita = await register_recruiter(client)
    ada = await experienced_candidate(client)
    grace = await experienced_candidate(client, email="grace@example.com")
    job = await create_published_job(client, rita)
    application = await submitted(client, ada, job["id"])
    url = f"/applications/{application['id']}"

    by_other_candidate = await client.post(f"{url}/withdraw", headers=grace.auth_headers)
    by_recruiter = await client.post(f"{url}/withdraw", headers=rita.auth_headers)
    candidate_advancing = await client.post(f"{url}/advance", headers=ada.auth_headers)
    withdrawn = await client.post(f"{url}/withdraw", headers=ada.auth_headers)
    withdrawn_again = await client.post(f"{url}/withdraw", headers=ada.auth_headers)

    assert by_other_candidate.status_code == 404
    assert by_recruiter.status_code == 403
    assert candidate_advancing.status_code == 403
    assert withdrawn.json()["status"] == "withdrawn"
    assert withdrawn.json()["decidedAt"] is None
    assert withdrawn_again.status_code == 409


async def test_applications_are_visible_only_to_their_candidate_and_the_job_owner(
    client: AsyncClient,
) -> None:
    rita = await register_recruiter(client)
    sam = await register_recruiter(client, email="sam@example.com")
    ada = await experienced_candidate(client)
    grace = await experienced_candidate(client, email="grace@example.com")
    job = await create_published_job(client, rita)
    application = await submitted(client, ada, job["id"])
    url = f"/applications/{application['id']}"

    as_candidate = await client.get(url, headers=ada.auth_headers)
    as_owner = await client.get(url, headers=rita.auth_headers)
    as_other_candidate = await client.get(url, headers=grace.auth_headers)
    as_other_recruiter = await client.get(url, headers=sam.auth_headers)
    other_recruiter_advancing = await client.post(f"{url}/advance", headers=sam.auth_headers)
    anonymous = await client.get(url)

    assert as_candidate.status_code == 200
    assert as_owner.status_code == 200
    assert as_other_candidate.status_code == 404
    assert as_other_recruiter.status_code == 404
    assert other_recruiter_advancing.status_code == 404
    assert anonymous.status_code == 401


async def test_lists_applications_by_viewer_with_filters_and_pagination(
    client: AsyncClient,
) -> None:
    rita = await register_recruiter(client)
    sam = await register_recruiter(client, email="sam@example.com")
    ada = await experienced_candidate(client)
    grace = await experienced_candidate(client, email="grace@example.com")
    rita_job = await create_published_job(client, rita, title="Rita role")
    sam_job = await create_published_job(client, sam, title="Sam role")
    ada_to_rita = await submitted(client, ada, rita_job["id"])
    await submitted(client, grace, rita_job["id"])
    await submitted(client, ada, sam_job["id"])
    await client.post(f"/applications/{ada_to_rita['id']}/reject", headers=rita.auth_headers)

    ada_view = await client.get("/applications", headers=ada.auth_headers)
    rita_view = await client.get("/applications", headers=rita.auth_headers)
    rita_by_job = await client.get(
        "/applications", params={"jobId": rita_job["id"], "status": ""}, headers=rita.auth_headers
    )
    rita_rejected = await client.get(
        "/applications", params={"status": "rejected"}, headers=rita.auth_headers
    )
    rita_on_sam_job = await client.get(
        "/applications", params={"jobId": sam_job["id"]}, headers=rita.auth_headers
    )
    first_page = await client.get(
        "/applications", params={"limit": 1, "offset": 0}, headers=rita.auth_headers
    )
    unknown_status = await client.get(
        "/applications", params={"status": "pending"}, headers=rita.auth_headers
    )

    assert ada_view.json()["total"] == 2
    assert {item["candidateId"] for item in ada_view.json()["items"]} == {ada.id}
    assert rita_view.json()["total"] == 2
    assert {item["jobId"] for item in rita_view.json()["items"]} == {rita_job["id"]}
    assert rita_by_job.json()["total"] == 2
    assert [item["id"] for item in rita_rejected.json()["items"]] == [ada_to_rita["id"]]
    assert rita_on_sam_job.json()["total"] == 0
    assert len(first_page.json()["items"]) == 1
    assert first_page.json()["total"] == 2
    assert unknown_status.status_code == 422


async def test_jobs_with_applications_keep_their_history(client: AsyncClient) -> None:
    rita = await register_recruiter(client)
    ada = await experienced_candidate(client)
    job = await create_published_job(client, rita)
    await submitted(client, ada, job["id"])
    await client.post(f"/jobs/{job['id']}/close", headers=rita.auth_headers)
    await client.post(f"/jobs/{job['id']}/reopen", headers=rita.auth_headers)

    delete_response = await client.delete(f"/jobs/{job['id']}", headers=rita.auth_headers)
    replace_stages = await client.put(
        f"/jobs/{job['id']}/hiring-stages",
        json={"hiringStages": [{"name": "Applied"}]},
        headers=rita.auth_headers,
    )
    republished = await publish_job(client, rita, job["id"])

    assert delete_response.status_code == 409
    assert delete_response.json()["error"]["code"] == "CONFLICT"
    assert replace_stages.status_code == 409
    assert replace_stages.json()["error"]["code"] == "CONFLICT_STATE"
    assert republished["status"] == "published"


async def test_recruiter_keeps_managing_applications_after_closing_the_job(
    client: AsyncClient,
) -> None:
    rita = await register_recruiter(client)
    ada = await experienced_candidate(client)
    job = await create_published_job(client, rita)
    application = await submitted(client, ada, job["id"])
    await client.post(f"/jobs/{job['id']}/close", headers=rita.auth_headers)

    advanced = await client.post(
        f"/applications/{application['id']}/advance", headers=rita.auth_headers
    )

    assert advanced.status_code == 200
    assert advanced.json()["currentStage"]["name"] == "Screening"


async def test_deleting_a_candidate_removes_their_applications(client: AsyncClient) -> None:
    rita = await register_recruiter(client)
    ada = await experienced_candidate(client)
    job = await create_published_job(client, rita)
    await submitted(client, ada, job["id"])

    deleted = await client.delete(f"/candidates/{ada.id}", headers=ada.auth_headers)
    remaining = await client.get("/applications", headers=rita.auth_headers)

    assert deleted.status_code == 204
    assert remaining.json()["total"] == 0
