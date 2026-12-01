import logging
import re
import time
import uuid

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from smarthire.common.error_envelope import build_error_response
from smarthire.common.errors import ErrorCode
from smarthire.common.request_id import REQUEST_ID_HEADER, current_request_id

ACCEPTABLE_INCOMING_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,128}$")

request_logger = logging.getLogger("smarthire.requests")


def choose_request_id(scope: Scope) -> str:
    incoming = Headers(scope=scope).get(REQUEST_ID_HEADER)
    if incoming and ACCEPTABLE_INCOMING_REQUEST_ID.match(incoming):
        return incoming
    return uuid.uuid4().hex


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = choose_request_id(scope)
        context_token = current_request_id.set(request_id)
        started_at = time.perf_counter()
        response_state = {"started": False, "status": 500}

        async def send_with_request_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message)[REQUEST_ID_HEADER] = request_id
                response_state["started"] = True
                response_state["status"] = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        except Exception:
            request_logger.exception("unhandled error")
            if response_state["started"]:
                raise
            response = build_error_response(
                status_code=500,
                code=ErrorCode.INTERNAL_ERROR,
                message="An unexpected error occurred",
            )
            await response(scope, receive, send_with_request_id)
        finally:
            request_logger.info(
                "request completed",
                extra={
                    "context": {
                        "method": scope["method"],
                        "path": scope["path"],
                        "status": response_state["status"],
                        "durationMs": round((time.perf_counter() - started_at) * 1000, 2),
                    }
                },
            )
            current_request_id.reset(context_token)
