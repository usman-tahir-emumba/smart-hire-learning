from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from smarthire.applications.router import router as applications_router
from smarthire.auth.router import router as auth_router
from smarthire.candidates.router import router as candidates_router
from smarthire.common.body_size_limit import BodySizeLimitMiddleware
from smarthire.common.error_handlers import register_error_handlers
from smarthire.common.logging_setup import configure_logging
from smarthire.common.request_context import RequestContextMiddleware
from smarthire.config import get_settings
from smarthire.database import dispose_engine
from smarthire.health.router import router as health_router
from smarthire.jobs.router import router as jobs_router
from smarthire.recruiters.router import router as recruiters_router

API_DESCRIPTION = (
    "SmartHire: recruiter, job and candidate management, job applications with hiring-stage "
    "tracking, and an asynchronous job publishing pipeline. "
    "Use POST /auth/token (or the Authorize button) to obtain a bearer token."
)


@asynccontextmanager
async def manage_database_connections(_app: FastAPI) -> AsyncIterator[None]:
    yield
    await dispose_engine()


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="SmartHire API",
        version="3.0.0",
        description=API_DESCRIPTION,
        lifespan=manage_database_connections,
    )
    register_error_handlers(app)
    app.add_middleware(BodySizeLimitMiddleware, max_body_bytes=settings.max_request_body_bytes)
    app.add_middleware(RequestContextMiddleware)

    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(recruiters_router)
    app.include_router(jobs_router)
    app.include_router(candidates_router)
    app.include_router(applications_router)
    return app
