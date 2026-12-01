from httpx import AsyncClient

from tests.api_helpers import (
    DEFAULT_TEST_PASSWORD,
    create_job,
    register_candidate,
    register_recruiter,
)


async def test_registers_recruiter_with_normalized_email(client: AsyncClient) -> None:
    response = await client.post(
        "/recruiters",
        json={
            "email": "  Rita@TalentSphere.Example ",
            "password": DEFAULT_TEST_PASSWORD,
            "fullName": "Rita Recruiter",
            "companyName": "TalentSphere",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "rita@talentsphere.example"
    assert body["fullName"] == "Rita Recruiter"
    assert body["companyName"] == "TalentSphere"


async def test_rejects_an_email_already_used_by_any_account(client: AsyncClient) -> None:
    await register_candidate(client, email="shared@example.com")

    response = await client.post(
        "/recruiters",
        json={"email": "SHARED@example.com", "password": DEFAULT_TEST_PASSWORD, "fullName": "Dup"},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "CONFLICT"


async def test_rejects_short_password(client: AsyncClient) -> None:
    response = await client.post(
        "/recruiters",
        json={"email": "short@example.com", "password": "short", "fullName": "Short"},
    )

    assert response.status_code == 422
    assert "password" in response.json()["error"]["details"]


async def test_lists_recruiters_filtered_by_name_for_signed_in_users(client: AsyncClient) -> None:
    rita = await register_recruiter(client, email="rita@example.com", fullName="Rita Recruiter")
    await register_recruiter(client, email="sam@example.com", fullName="Sam Sourcer")

    anonymous = await client.get("/recruiters")
    filtered = await client.get("/recruiters", params={"name": "rita"}, headers=rita.auth_headers)

    assert anonymous.status_code == 401
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["email"] == "rita@example.com"


async def test_updates_own_profile_but_never_email(client: AsyncClient) -> None:
    rita = await register_recruiter(client)

    response = await client.patch(
        f"/recruiters/{rita.id}",
        json={"fullName": "Rita R.", "companyName": None, "email": "new@example.com"},
        headers=rita.auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["fullName"] == "Rita R."
    assert response.json()["companyName"] is None
    assert response.json()["email"] == rita.email


async def test_rejects_null_for_required_profile_field(client: AsyncClient) -> None:
    rita = await register_recruiter(client)

    response = await client.patch(
        f"/recruiters/{rita.id}", json={"fullName": None}, headers=rita.auth_headers
    )

    assert response.status_code == 422
    assert "fullName" in response.json()["error"]["details"]


async def test_forbids_changing_another_recruiters_profile(client: AsyncClient) -> None:
    rita = await register_recruiter(client, email="rita@example.com")
    sam = await register_recruiter(client, email="sam@example.com")

    update = await client.patch(
        f"/recruiters/{rita.id}", json={"fullName": "Hijacked"}, headers=sam.auth_headers
    )
    removal = await client.delete(f"/recruiters/{rita.id}", headers=sam.auth_headers)

    assert update.status_code == 403
    assert removal.status_code == 403
    assert update.json()["error"]["code"] == "FORBIDDEN"


async def test_refuses_to_delete_recruiter_who_still_owns_jobs(client: AsyncClient) -> None:
    rita = await register_recruiter(client)
    await create_job(client, rita)

    response = await client.delete(f"/recruiters/{rita.id}", headers=rita.auth_headers)

    assert response.status_code == 409
    assert "still owns jobs" in response.json()["error"]["message"]


async def test_deletes_recruiter_without_jobs_and_their_login(client: AsyncClient) -> None:
    rita = await register_recruiter(client)

    response = await client.delete(f"/recruiters/{rita.id}", headers=rita.auth_headers)
    login = await client.post(
        "/auth/token", data={"username": rita.email, "password": DEFAULT_TEST_PASSWORD}
    )

    assert response.status_code == 204
    assert login.status_code == 401


async def test_rejects_non_uuid_recruiter_id(client: AsyncClient) -> None:
    rita = await register_recruiter(client)

    response = await client.get("/recruiters/not-a-uuid", headers=rita.auth_headers)

    assert response.status_code == 422
    assert "recruiter_id" in response.json()["error"]["details"]
