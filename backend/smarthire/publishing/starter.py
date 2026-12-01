import asyncio
import logging
from functools import lru_cache
from typing import Annotated, Protocol

from fastapi import Depends
from temporalio.client import Client
from temporalio.exceptions import WorkflowAlreadyStartedError
from temporalio.service import RPCError

from smarthire.config import Settings, get_settings
from smarthire.publishing.contracts import JobPublication
from smarthire.publishing.workflow import PublishJobWorkflow

publication_logger = logging.getLogger("smarthire.publishing")


class PublicationStartError(Exception):
    pass


class PublicationStarter(Protocol):
    async def start(self, publication: JobPublication) -> None: ...


async def connect_to_temporal(settings: Settings) -> Client:
    async with asyncio.timeout(settings.temporal_connect_timeout_seconds):
        return await Client.connect(
            settings.temporal_address, namespace=settings.temporal_namespace
        )


class TemporalPublicationStarter:
    def __init__(self, settings: Settings, client: Client | None = None) -> None:
        self._settings = settings
        self._client = client
        self._connecting = asyncio.Lock()

    async def start(self, publication: JobPublication) -> None:
        try:
            client = await self._connected_client()
            await client.start_workflow(
                PublishJobWorkflow.run,
                publication,
                id=publication.workflow_id,
                task_queue=self._settings.job_publication_task_queue,
            )
        except WorkflowAlreadyStartedError:
            return
        except (RPCError, RuntimeError, OSError, TimeoutError) as error:
            publication_logger.warning(
                "could not start job publication workflow",
                extra={"context": {"jobId": publication.job_id, "error": str(error)}},
            )
            raise PublicationStartError(str(error)) from error

    async def _connected_client(self) -> Client:
        async with self._connecting:
            if self._client is None:
                self._client = await connect_to_temporal(self._settings)
            return self._client


@lru_cache
def get_publication_starter() -> PublicationStarter:
    return TemporalPublicationStarter(get_settings())


PublicationStarterDependency = Annotated[PublicationStarter, Depends(get_publication_starter)]
