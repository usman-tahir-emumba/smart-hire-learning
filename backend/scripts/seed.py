import asyncio
import os
from dataclasses import dataclass, field
from typing import Any

import httpx

BASE_URL = os.environ.get("SEED_BASE_URL", "http://localhost:8000")
DEMO_PASSWORD = os.environ.get("SEED_PASSWORD", "SmartHire-demo-2026")
API_READINESS_ATTEMPTS = 30


@dataclass(frozen=True)
class RecruiterSeed:
    email: str
    full_name: str
    company_name: str


@dataclass(frozen=True)
class JobSeed:
    recruiter_email: str
    title: str
    description: str
    employment_type: str
    required_skills: list[str]
    min_experience: int
    max_applications: int | None = None
    hiring_stages: list[dict[str, Any]] | None = None
    lifecycle_actions: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class CandidateSeed:
    email: str
    full_name: str
    headline: str
    experience_years: int
    skills: list[str]


RECRUITERS = [
    RecruiterSeed("recruiter1@abc.com", "Rita Recruiter", "TalentSphere"),
    RecruiterSeed("sam.sourcer@talentsphere.example", "Sam Sourcer", "TalentSphere"),
]

JOBS = [
    JobSeed(
        recruiter_email="rita.recruiter@talentsphere.example",
        title="Senior Backend Engineer",
        description="Design and build scalable services and APIs.",
        employment_type="full_time",
        required_skills=["python", "fastapi", "postgresql"],
        min_experience=5,
        max_applications=100,
        hiring_stages=[
            {"name": "Applied"},
            {"name": "Phone Screen"},
            {"name": "Technical Interview", "isInterviewStage": True},
            {"name": "System Design Interview", "isInterviewStage": True},
            {"name": "Offer"},
        ],
        lifecycle_actions=["publish"],
    ),
    JobSeed(
        recruiter_email="rita.recruiter@talentsphere.example",
        title="Frontend Engineer",
        description="Build responsive interfaces for the recruiter console.",
        employment_type="full_time",
        required_skills=["react", "typescript", "css"],
        min_experience=3,
        lifecycle_actions=["publish"],
    ),
    JobSeed(
        recruiter_email="sam.sourcer@talentsphere.example",
        title="DevOps Engineer",
        description="Own CI/CD, containers, and observability.",
        employment_type="contract",
        required_skills=["docker", "kubernetes", "terraform"],
        min_experience=4,
        lifecycle_actions=["publish"],
    ),
    JobSeed(
        recruiter_email="sam.sourcer@talentsphere.example",
        title="QA Automation Engineer",
        description="Automate end-to-end and integration testing.",
        employment_type="part_time",
        required_skills=["playwright", "python"],
        min_experience=2,
    ),
    JobSeed(
        recruiter_email="sam.sourcer@talentsphere.example",
        title="Data Platform Intern",
        description="Support data pipelines and analytics tooling.",
        employment_type="internship",
        required_skills=["python", "sql"],
        min_experience=0,
        lifecycle_actions=["publish", "close"],
    ),
]

CANDIDATES = [
    CandidateSeed(
        "ada.lovelace@example.com",
        "Ada Lovelace",
        "Backend engineer",
        8,
        ["python", "postgresql", "fastapi", "go"],
    ),
    CandidateSeed(
        "grace.hopper@example.com", "Grace Hopper", "Systems engineer", 12, ["python", "sql", "c"]
    ),
    CandidateSeed(
        "linus.torvalds@example.com",
        "Linus Torvalds",
        "Platform engineer",
        15,
        ["docker", "kubernetes", "c"],
    ),
    CandidateSeed(
        "margaret.hamilton@example.com",
        "Margaret Hamilton",
        "Frontend engineer",
        4,
        ["react", "typescript", "css"],
    ),
    CandidateSeed(
        "katherine.johnson@example.com",
        "Katherine Johnson",
        "Junior data engineer",
        1,
        ["python", "sql"],
    ),
]


def describe_failure(response: httpx.Response) -> object:
    try:
        body = response.json()
    except ValueError:
        return response.text
    return body.get("error", body) if isinstance(body, dict) else body


async def wait_for_api(client: httpx.AsyncClient) -> None:
    for _ in range(API_READINESS_ATTEMPTS):
        try:
            if (await client.get("/health/ready")).status_code == 200:
                return
        except httpx.TransportError:
            pass
        await asyncio.sleep(1)
    raise RuntimeError(f"API not reachable at {BASE_URL}")


async def sign_in(client: httpx.AsyncClient, email: str) -> dict[str, str] | None:
    response = await client.post("/auth/token", data={"username": email, "password": DEMO_PASSWORD})
    if response.status_code != 200:
        print(f"sign-in failed:    {email} ({response.status_code})", describe_failure(response))
        return None
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def seed_recruiters(client: httpx.AsyncClient) -> dict[str, dict[str, str]]:
    auth_headers_by_email: dict[str, dict[str, str]] = {}
    for recruiter in RECRUITERS:
        response = await client.post(
            "/recruiters",
            json={
                "email": recruiter.email,
                "password": DEMO_PASSWORD,
                "fullName": recruiter.full_name,
                "companyName": recruiter.company_name,
            },
        )
        if response.status_code == 201:
            print(f"recruiter created: {recruiter.email}")
        elif response.status_code == 409:
            print(f"recruiter exists:  {recruiter.email}")
        else:
            print(
                f"recruiter failed:  {recruiter.email} ({response.status_code})",
                describe_failure(response),
            )
            continue
        headers = await sign_in(client, recruiter.email)
        if headers:
            auth_headers_by_email[recruiter.email] = headers
    return auth_headers_by_email


async def seed_candidates(client: httpx.AsyncClient) -> None:
    for candidate in CANDIDATES:
        response = await client.post(
            "/candidates",
            json={
                "email": candidate.email,
                "password": DEMO_PASSWORD,
                "fullName": candidate.full_name,
                "headline": candidate.headline,
                "experienceYears": candidate.experience_years,
                "skills": candidate.skills,
            },
        )
        outcome = {201: "created:", 409: "exists: "}.get(response.status_code)
        if outcome:
            print(f"candidate {outcome} {candidate.email}")
        else:
            print(
                f"candidate failed:  {candidate.email} ({response.status_code})",
                describe_failure(response),
            )


async def read_own_job_titles(client: httpx.AsyncClient, headers: dict[str, str]) -> set[str]:
    """Titles of every job the signed-in recruiter owns, in any status."""
    me = await client.get("/auth/me", headers=headers)
    me.raise_for_status()
    titles: set[str] = set()
    offset = 0
    while True:
        response = await client.get(
            "/jobs",
            params={"recruiterId": me.json()["id"], "limit": 100, "offset": offset},
            headers=headers,
        )
        response.raise_for_status()
        page = response.json()
        titles.update(item["title"] for item in page["items"])
        offset += len(page["items"])
        if not page["items"] or offset >= page["total"]:
            return titles


async def seed_jobs(
    client: httpx.AsyncClient, auth_headers_by_email: dict[str, dict[str, str]]
) -> None:
    existing_titles_by_email: dict[str, set[str]] = {}
    for job in JOBS:
        headers = auth_headers_by_email.get(job.recruiter_email)
        if headers is None:
            print(f"job skipped: {job.title} (recruiter {job.recruiter_email} unavailable)")
            continue
        if job.recruiter_email not in existing_titles_by_email:
            existing_titles_by_email[job.recruiter_email] = await read_own_job_titles(
                client, headers
            )
        if job.title in existing_titles_by_email[job.recruiter_email]:
            print(f"job exists:  {job.title}")
            continue
        payload: dict[str, Any] = {
            "title": job.title,
            "description": job.description,
            "employmentType": job.employment_type,
            "requiredSkills": job.required_skills,
            "minExperience": job.min_experience,
            "maxApplications": job.max_applications,
        }
        if job.hiring_stages:
            payload["hiringStages"] = job.hiring_stages
        response = await client.post("/jobs", json=payload, headers=headers)
        if response.status_code != 201:
            print(f"job failed: {job.title} ({response.status_code})", describe_failure(response))
            continue
        job_id = response.json()["id"]
        print(f"job created: {job.title}")
        for action in job.lifecycle_actions:
            transition = await client.post(f"/jobs/{job_id}/{action}", headers=headers)
            outcome = (
                transition.json().get("status") if transition.is_success else transition.status_code
            )
            print(f"  {action:<7} -> {outcome}")


async def read_total(client: httpx.AsyncClient, path: str, headers: dict[str, str]) -> object:
    response = await client.get(path, params={"limit": 1}, headers=headers)
    return response.json().get("total", "?") if response.is_success else response.status_code


async def seed() -> None:
    print(f"Seeding SmartHire at {BASE_URL}")
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=30) as client:
        await wait_for_api(client)
        auth_headers_by_email = await seed_recruiters(client)
        await seed_candidates(client)
        await seed_jobs(client, auth_headers_by_email)
        recruiter_headers = next(iter(auth_headers_by_email.values()), {})
        print(
            "Done. "
            f"Recruiters: {await read_total(client, '/recruiters', recruiter_headers)}, "
            f"Published jobs: {await read_total(client, '/jobs', {})}, "
            f"Candidates: {await read_total(client, '/candidates', recruiter_headers)}"
        )
        print(f"Every demo account signs in with the password: {DEMO_PASSWORD}")


if __name__ == "__main__":
    asyncio.run(seed())
