import asyncio
import logging

from temporalio.client import Client
from temporalio.worker import Worker

from smarthire.common.logging_setup import configure_logging
from smarthire.config import Settings, get_settings
from smarthire.database import dispose_engine
from smarthire.publishing.activities import PUBLICATION_ACTIVITIES
from smarthire.publishing.starter import connect_to_temporal
from smarthire.publishing.workflow import PublishJobWorkflow

CONNECT_ATTEMPTS = 30
CONNECT_RETRY_DELAY_SECONDS = 2.0

worker_logger = logging.getLogger("smarthire.publishing.worker")


async def connect_with_retry(settings: Settings) -> Client:
    for attempt in range(1, CONNECT_ATTEMPTS + 1):
        try:
            return await connect_to_temporal(settings)
        except (RuntimeError, OSError, TimeoutError) as error:
            worker_logger.warning(
                "temporal not reachable yet",
                extra={"context": {"attempt": attempt, "error": str(error)}},
            )
            await asyncio.sleep(CONNECT_RETRY_DELAY_SECONDS)
    raise RuntimeError(f"Temporal at {settings.temporal_address} is unreachable")


def build_publication_worker(client: Client, task_queue: str) -> Worker:
    return Worker(
        client,
        task_queue=task_queue,
        workflows=[PublishJobWorkflow],
        activities=list(PUBLICATION_ACTIVITIES),
    )


async def run_publication_worker() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    client = await connect_with_retry(settings)
    worker_logger.info(
        "job publication worker started",
        extra={"context": {"taskQueue": settings.job_publication_task_queue}},
    )
    try:
        await build_publication_worker(client, settings.job_publication_task_queue).run()
    finally:
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(run_publication_worker())
