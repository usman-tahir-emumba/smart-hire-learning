from httpx import AsyncClient

from tests.api_helpers import DEFAULT_TEST_PASSWORD, register_candidate, register_recruiter


async def test_registers_candidate_with_normalized_email_and_skills(client: AsyncClient) -> None:
    response = await client.post(
        "/candidates",
        json={
            "email": "Ada@Example.com",
            "password": DEFAULT_TEST_PASSWORD,
            "fullName": "Ada Lovelace",
            "experienceYears": 8,
            "skills": [" Python ", "python", "PostgreSQL", ""],
            "resumeUrl": "https://example.com/ada.pdf",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "ada@example.com"
    assert body["skills"] == ["python", "postgresql"]
    assert body["resumeUrl"] == "https://example.com/ada.pdf"


async def test_rejects_duplicate_candidate_email(client: AsyncClient) -> None:
    await register_candidate(client, email="ada@example.com")

    response = await client.post(
        "/candidates",
        json={"email": "ada@example.com", "password": DEFAULT_TEST_PASSWORD, "fullName": "Ada"},
    )

    assert response.status_code == 409


async def test_only_recruiters_can_search_candidates(client: AsyncClient) -> None:
    candidate = await register_candidate(client)

    anonymous = await client.get("/candidates")
    as_candidate = await client.get("/candidates", headers=candidate.auth_headers)

    assert anonymous.status_code == 401
    assert as_candidate.status_code == 403


async def test_filters_candidates_by_skill_name_and_experience(client: AsyncClient) -> None:
    recruiter = await register_recruiter(client)
    await register_candidate(
        client,
        email="ada@example.com",
        fullName="Ada Lovelace",
        experienceYears=8,
        skills=["python", "go"],
    )
    await register_candidate(
        client,
        email="grace@example.com",
        fullName="Grace Hopper",
        experienceYears=2,
        skills=["python"],
    )

    by_skill = await client.get(
        "/candidates", params={"skill": "GO"}, headers=recruiter.auth_headers
    )
    by_experience = await client.get(
        "/candidates",
        params={"skill": "python", "minExperience": 5},
        headers=recruiter.auth_headers,
    )
    by_name = await client.get(
        "/candidates",
        params={"name": "hopper", "minExperience": ""},
        headers=recruiter.auth_headers,
    )

    assert [item["email"] for item in by_skill.json()["items"]] == ["ada@example.com"]
    assert [item["email"] for item in by_experience.json()["items"]] == ["ada@example.com"]
    assert [item["email"] for item in by_name.json()["items"]] == ["grace@example.com"]


async def test_rejects_non_numeric_min_experience(client: AsyncClient) -> None:
    recruiter = await register_recruiter(client)

    response = await client.get(
        "/candidates", params={"minExperience": "lots"}, headers=recruiter.auth_headers
    )

    assert response.status_code == 422
    assert "minExperience" in response.json()["error"]["details"]


async def test_candidate_sees_only_their_own_profile(client: AsyncClient) -> None:
    ada = await register_candidate(client, email="ada@example.com")
    grace = await register_candidate(client, email="grace@example.com")
    recruiter = await register_recruiter(client)

    own = await client.get(f"/candidates/{ada.id}", headers=ada.auth_headers)
    other = await client.get(f"/candidates/{grace.id}", headers=ada.auth_headers)
    by_recruiter = await client.get(f"/candidates/{grace.id}", headers=recruiter.auth_headers)

    assert own.status_code == 200
    assert other.status_code == 403
    assert by_recruiter.status_code == 200


async def test_candidate_updates_own_profile_but_not_email(client: AsyncClient) -> None:
    ada = await register_candidate(client)

    response = await client.patch(
        f"/candidates/{ada.id}",
        json={"headline": "Backend engineer", "skills": ["Rust"], "email": "x@example.com"},
        headers=ada.auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["headline"] == "Backend engineer"
    assert response.json()["skills"] == ["rust"]
    assert response.json()["email"] == ada.email


async def test_recruiter_cannot_edit_a_candidate(client: AsyncClient) -> None:
    ada = await register_candidate(client)
    recruiter = await register_recruiter(client)

    response = await client.patch(
        f"/candidates/{ada.id}", json={"headline": "Edited"}, headers=recruiter.auth_headers
    )

    assert response.status_code == 403


async def test_returns_not_found_for_missing_candidate(client: AsyncClient) -> None:
    recruiter = await register_recruiter(client)

    response = await client.get(
        "/candidates/00000000-0000-0000-0000-000000000000", headers=recruiter.auth_headers
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"
