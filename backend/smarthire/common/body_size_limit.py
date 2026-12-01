from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from smarthire.common.error_envelope import build_error_response
from smarthire.common.errors import ErrorCode


def declared_body_size(scope: Scope) -> int | None:
    content_length = Headers(scope=scope).get("content-length")
    if content_length is None or not content_length.isdigit():
        return None
    return int(content_length)


class BodySizeLimitMiddleware:
    def __init__(self, app: ASGIApp, max_body_bytes: int) -> None:
        self.app = app
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        body_size = declared_body_size(scope) if scope["type"] == "http" else None
        if body_size is not None and body_size > self.max_body_bytes:
            response = build_error_response(
                status_code=413,
                code=ErrorCode.PAYLOAD_TOO_LARGE,
                message=f"Request body exceeds {self.max_body_bytes} bytes",
            )
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)
