from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError

with workflow.unsafe.imports_passed_through():
    from smarthire.publishing.activities import (
        break_down_job_description,
        extract_skills_and_keywords,
        finalize_publication,
        load_publication_content,
        record_publication_failure,
    )
    from smarthire.publishing.contracts import (
        JobPublication,
        PublicationAnalysis,
        PublicationFailure,
        PublicationOutcome,
    )

ACTIVITY_TIMEOUT = timedelta(seconds=30)
STEP_RETRY_POLICY = RetryPolicy(
    initial_interval=timedelta(seconds=1),
    backoff_coefficient=2.0,
    maximum_interval=timedelta(seconds=30),
    maximum_attempts=5,
)
FAILURE_RECORDING_RETRY_POLICY = RetryPolicy(
    initial_interval=timedelta(seconds=1),
    backoff_coefficient=2.0,
    maximum_interval=timedelta(minutes=1),
)


def describe_failure(error: ActivityError) -> str:
    cause = error.cause if error.cause is not None else error
    return f"Publishing step {error.activity_type} failed: {cause}"


@workflow.defn
class PublishJobWorkflow:
    @workflow.run
    async def run(self, publication: JobPublication) -> PublicationOutcome:
        try:
            return await self._run_pipeline(publication)
        except ActivityError as error:
            await workflow.execute_activity(
                record_publication_failure,
                PublicationFailure(publication=publication, reason=describe_failure(error)),
                start_to_close_timeout=ACTIVITY_TIMEOUT,
                retry_policy=FAILURE_RECORDING_RETRY_POLICY,
            )
            return PublicationOutcome.FAILED

    async def _run_pipeline(self, publication: JobPublication) -> PublicationOutcome:
        loaded = await workflow.execute_activity(
            load_publication_content,
            publication,
            start_to_close_timeout=ACTIVITY_TIMEOUT,
            retry_policy=STEP_RETRY_POLICY,
        )
        if not loaded.available or loaded.content is None:
            return PublicationOutcome.SUPERSEDED
        skills_and_keywords = await workflow.execute_activity(
            extract_skills_and_keywords,
            loaded.content,
            start_to_close_timeout=ACTIVITY_TIMEOUT,
            retry_policy=STEP_RETRY_POLICY,
        )
        sections = await workflow.execute_activity(
            break_down_job_description,
            loaded.content,
            start_to_close_timeout=ACTIVITY_TIMEOUT,
            retry_policy=STEP_RETRY_POLICY,
        )
        finalized = await workflow.execute_activity(
            finalize_publication,
            PublicationAnalysis(
                publication=publication,
                skills_and_keywords=skills_and_keywords,
                sections=sections,
            ),
            start_to_close_timeout=ACTIVITY_TIMEOUT,
            retry_policy=STEP_RETRY_POLICY,
        )
        return PublicationOutcome.PUBLISHED if finalized else PublicationOutcome.SUPERSEDED
