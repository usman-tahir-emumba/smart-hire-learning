import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from smarthire.database import get_engine

router = APIRouter(prefix="/health", tags=["health"])

health_logger = logging.getLogger("smarthire.health")


@router.get("/live", summary="Liveness probe")
async def report_liveness() -> dict[str, str]:
    return {"status": "alive"}


@router.get(
    "/ready",
    summary="Readiness probe (checks the database)",
    responses={503: {"description": "Database unreachable"}},
)
async def report_readiness() -> JSONResponse:
    try:
        async with get_engine().connect() as connection:
            await connection.execute(text("SELECT 1"))
    except Exception:
        health_logger.warning("database unreachable", exc_info=True)
        return JSONResponse(status_code=503, content={"status": "unavailable", "database": "down"})
    return JSONResponse(status_code=200, content={"status": "ready", "database": "up"})
