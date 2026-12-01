import type { ApplicationStatus, HiringStage } from "../api/types";

export function StagePipeline({
  stages,
  currentPosition,
  applicationStatus,
}: {
  stages: HiringStage[];
  currentPosition?: number | null;
  applicationStatus?: ApplicationStatus;
}) {
  const finalStep = applicationStatus === "hired" || applicationStatus === "rejected" || applicationStatus === "withdrawn";
  return (
    <ol className="pipeline">
      {stages.map((stage) => {
        const reached = currentPosition != null && stage.position <= currentPosition;
        const current = !finalStep && currentPosition === stage.position;
        return (
          <li key={stage.position} className={`pipeline-step ${reached ? "reached" : ""} ${current ? "current" : ""}`}>
            <span className="pipeline-index">{stage.position}</span>
            {stage.name}
            {stage.isInterviewStage && <span title="Interview stage"> 🎤</span>}
          </li>
        );
      })}
      {finalStep && <li className={`pipeline-step outcome-${applicationStatus}`}>{applicationStatus}</li>}
    </ol>
  );
}
