from httpx import AsyncClient

from tests.api_helpers import register_recruiter


async def test_reports_liveness_and_readiness(client: AsyncClient) -> None:
    live = await client.get("/health/live")
    ready = await client.get("/health/ready")

    assert live.status_code == 200
    assert ready.status_code == 200
    assert ready.json()["database"] == "up"


async def test_answers_malformed_json_with_400_and_request_id(client: AsyncClient) -> None:
    rita = await register_recruiter(client)

    response = await client.post(
        "/jobs",
        content=b'{"title": ',
        headers={**rita.auth_headers, "Content-Type": "application/json"},
    )

    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "MALFORMED_JSON"
    assert error["requestId"] == response.headers["X-Request-ID"]


async def test_propagates_a_safe_incoming_request_id(client: AsyncClient) -> None:
    accepted = await client.get("/health/live", headers={"X-Request-ID": "trace-123"})
    replaced = await client.get("/health/live", headers={"X-Request-ID": "bad id with spaces"})

    assert accepted.headers["X-Request-ID"] == "trace-123"
    assert replaced.headers["X-Request-ID"] != "bad id with spaces"


async def test_rejects_oversized_body(client: AsyncClient) -> None:
    response = await client.post(
        "/candidates",
        content=b"x" * (1_048_576 + 1),
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"


async def test_answers_unknown_route_with_error_envelope(client: AsyncClient) -> None:
    response = await client.get("/no-such-route")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


async def test_serves_openapi_with_bearer_security(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    schemes = response.json()["components"]["securitySchemes"]
    assert schemes["OAuth2PasswordBearer"]["flows"]["password"]["tokenUrl"] == "/auth/token"
