from smarthire.publishing.activities import (
    break_down_job_description,
    extract_skills_and_keywords,
    finalize_publication,
    load_publication_content,
)
from smarthire.publishing.contracts import JobPublication, PublicationAnalysis
from smarthire.publishing.starter import PublicationStartError


async def run_publication_steps(publication: JobPublication) -> bool:
    loaded = await load_publication_content(publication)
    if not loaded.available or loaded.content is None:
        return False
    skills_and_keywords = await extract_skills_and_keywords(loaded.content)
    sections = await break_down_job_description(loaded.content)
    return await finalize_publication(
        PublicationAnalysis(
            publication=publication,
            skills_and_keywords=skills_and_keywords,
            sections=sections,
        )
    )


class FakePublicationStarter:
    def __init__(self) -> None:
        self.started: list[JobPublication] = []
        self.completes_immediately = True
        self.unavailable = False

    async def start(self, publication: JobPublication) -> None:
        if self.unavailable:
            raise PublicationStartError("Temporal is unreachable")
        self.started.append(publication)
        if self.completes_immediately:
            await run_publication_steps(publication)
