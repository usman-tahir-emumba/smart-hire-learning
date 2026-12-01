from smarthire.jobs.schemas import HiringStageInput

DEFAULT_HIRING_STAGES: tuple[HiringStageInput, ...] = (
    HiringStageInput(name="Applied"),
    HiringStageInput(name="Screening"),
    HiringStageInput(name="Interview", is_interview_stage=True),
    HiringStageInput(name="Offer"),
)
