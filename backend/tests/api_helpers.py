from dataclasses import dataclass
from typing import Any

from httpx import AsyncClient

DEFAULT_TEST_PASSWORD = "correct-horse-battery"


@dataclass(frozen=True)
class RegisteredUser:
    id: str
    email: str
    access_token: str

    @property
    def auth_headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.access_token}"}


async def obtain_access_token(client: AsyncClient, email: str, password: str) -> str:
    response = await client.post("/auth/token", data={"username": email, "password": password})
    assert response.status_code == 200, response.text
    return str(response.json()["access_token"])


async def register_recruiter(
    client: AsyncClient, email: str = "rita@talentsphere.example", **profile: Any
) -> RegisteredUser:
    response = await client.post(
        "/recruiters",
        json={
            "email": email,
            "password": DEFAULT_TEST_PASSWORD,
            "fullName": "Rita Recruiter",
            "companyName": "TalentSphere",
            **profile,
        },
    )
    assert response.status_code == 201, response.text
    token = await obtain_access_token(client, email, DEFAULT_TEST_PASSWORD)
    return RegisteredUser(id=response.json()["id"], email=email, access_token=token)


async def register_candidate(
    client: AsyncClient, email: str = "ada@example.com", **profile: Any
) -> RegisteredUser:
    response = await client.post(
        "/candidates",
        json={
            "email": email,
            "password": DEFAULT_TEST_PASSWORD,
            "fullName": "Ada Lovelace",
            **profile,
        },
    )
    assert response.status_code == 201, response.text
    token = await obtain_access_token(client, email, DEFAULT_TEST_PASSWORD)
    return RegisteredUser(id=response.json()["id"], email=email, access_token=token)


def job_payload(**overrides: Any) -> dict[str, Any]:
    return {
        "title": "Senior Backend Engineer",
        "description": "Design and build scalable services.",
        "employmentType": "full_time",
        "requiredSkills": ["Python", "PostgreSQL"],
        "minExperience": 5,
        **overrides,
    }


async def create_job(
    client: AsyncClient, owner: RegisteredUser, **overrides: Any
) -> dict[str, Any]:
    response = await client.post("/jobs", json=job_payload(**overrides), headers=owner.auth_headers)
    assert response.status_code == 201, response.text
    created: dict[str, Any] = response.json()
    return created


async def publish_job(client: AsyncClient, owner: RegisteredUser, job_id: str) -> dict[str, Any]:
    response = await client.post(f"/jobs/{job_id}/publish", headers=owner.auth_headers)
    assert response.status_code == 202, response.text
    published: dict[str, Any] = response.json()
    return published


async def create_published_job(
    client: AsyncClient, owner: RegisteredUser, **overrides: Any
) -> dict[str, Any]:
    job = await create_job(client, owner, **overrides)
    published = await publish_job(client, owner, job["id"])
    assert published["status"] == "published", published
    return published


async def apply_to_job(
    client: AsyncClient,
    candidate: RegisteredUser,
    job_id: str,
    idempotency_key: str | None = None,
    **body: Any,
) -> Any:
    headers = dict(candidate.auth_headers)
    if idempotency_key is not None:
        headers["Idempotency-Key"] = idempotency_key
    return await client.post("/applications", json={"jobId": job_id, **body}, headers=headers)
