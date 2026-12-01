from datetime import UTC, datetime, timedelta

import jwt
from httpx import AsyncClient

from tests.api_helpers import DEFAULT_TEST_PASSWORD, register_candidate, register_recruiter
from tests.conftest import TEST_JWT_SECRET_KEY


async def test_issues_bearer_token_for_valid_credentials(client: AsyncClient) -> None:
    await register_recruiter(client, email="rita@talentsphere.example")

    response = await client.post(
        "/auth/token",
        data={"username": "RITA@talentsphere.example", "password": DEFAULT_TEST_PASSWORD},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] > 0
    claims = jwt.decode(body["access_token"], TEST_JWT_SECRET_KEY, algorithms=["HS256"])
    assert claims["role"] == "recruiter"


async def test_rejects_wrong_password_and_unknown_email_identically(client: AsyncClient) -> None:
    await register_candidate(client, email="ada@example.com")

    wrong_password = await client.post(
        "/auth/token", data={"username": "ada@example.com", "password": "not-the-password"}
    )
    unknown_email = await client.post(
        "/auth/token", data={"username": "nobody@example.com", "password": "not-the-password"}
    )

    for response in (wrong_password, unknown_email):
        assert response.status_code == 401
        assert response.headers["WWW-Authenticate"] == "Bearer"
        assert response.json()["error"]["code"] == "UNAUTHORIZED"
    assert wrong_password.json()["error"]["message"] == unknown_email.json()["error"]["message"]


async def test_identifies_the_account_behind_a_token(client: AsyncClient) -> None:
    candidate = await register_candidate(client, email="ada@example.com")

    response = await client.get("/auth/me", headers=candidate.auth_headers)

    assert response.status_code == 200
    assert response.json() == {"id": candidate.id, "email": "ada@example.com", "role": "candidate"}


async def test_requires_a_token_for_protected_routes(client: AsyncClient) -> None:
    response = await client.get("/auth/me")

    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Authentication required"


async def test_rejects_tampered_and_expired_tokens(client: AsyncClient) -> None:
    candidate = await register_candidate(client)
    issued_at = datetime.now(tz=UTC) - timedelta(hours=2)
    expired_token = jwt.encode(
        {
            "sub": candidate.id,
            "role": "candidate",
            "iat": issued_at,
            "exp": issued_at + timedelta(minutes=5),
        },
        TEST_JWT_SECRET_KEY,
        algorithm="HS256",
    )
    forged_token = jwt.encode(
        {
            "sub": candidate.id,
            "role": "recruiter",
            "iat": datetime.now(tz=UTC),
            "exp": datetime.now(tz=UTC) + timedelta(minutes=5),
        },
        "a-different-secret-key-that-is-long-enough",
        algorithm="HS256",
    )

    expired = await client.get("/auth/me", headers={"Authorization": f"Bearer {expired_token}"})
    forged = await client.get("/auth/me", headers={"Authorization": f"Bearer {forged_token}"})
    garbage = await client.get("/auth/me", headers={"Authorization": "Bearer not-a-jwt"})

    assert expired.status_code == 401
    assert expired.json()["error"]["message"] == "Access token has expired"
    assert forged.status_code == 401
    assert garbage.status_code == 401


async def test_rejects_token_of_a_deleted_account(client: AsyncClient) -> None:
    candidate = await register_candidate(client)
    deleted = await client.delete(f"/candidates/{candidate.id}", headers=candidate.auth_headers)
    assert deleted.status_code == 204

    response = await client.get("/auth/me", headers=candidate.auth_headers)

    assert response.status_code == 401


async def test_never_returns_password_material(client: AsyncClient) -> None:
    response = await client.post(
        "/recruiters",
        json={"email": "sam@example.com", "password": DEFAULT_TEST_PASSWORD, "fullName": "Sam"},
    )

    assert response.status_code == 201
    assert "password" not in response.text
    assert "passwordHash" not in response.json()
