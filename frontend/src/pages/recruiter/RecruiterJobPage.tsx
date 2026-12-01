import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { jobsApi, type JobStatusAction } from "../../api/jobs";
import type { HiringStageInput, Job, JobStatus } from "../../api/types";
import { ErrorPanel, FieldMessages } from "../../components/ErrorPanel";
import { HiringStagesEditor, JobForm, jobFieldsFrom, jobFormValuesFrom, type JobFormValues } from "../../components/JobForm";
import { StagePipeline } from "../../components/StagePipeline";
import { StatusBadge } from "../../components/StatusBadge";
import { formatDateTime, humanize } from "../../formValues";
import { useNotifications } from "../../notifications/NotificationContext";
import { useEmailEvents } from "../../notifications/useEmailEvents";
import { useLoader } from "../../useLoader";
import { JobApplicantsPanel } from "./JobApplicantsPanel";

const STATUS_ACTIONS: { action: JobStatusAction; label: string; allowedFrom: JobStatus[] }[] = [
  { action: "publish", label: "Publish", allowedFrom: ["draft"] },
  { action: "close", label: "Close", allowedFrom: ["draft", "published"] },
  { action: "reopen", label: "Reopen (back to draft)", allowedFrom: ["closed"] },
];

export function RecruiterJobPage() {
  const { jobId = "" } = useParams();
  const navigate = useNavigate();
  const { notify, notifyError } = useNotifications();
  const emails = useEmailEvents();
  const job = useLoader(() => jobsApi.get(jobId), [jobId]);
  const [statusError, setStatusError] = useState<unknown>(null);
  const [detailsError, setDetailsError] = useState<unknown>(null);
  const [stagesError, setStagesError] = useState<unknown>(null);
  const [stages, setStages] = useState<HiringStageInput[]>([]);

  useEffect(() => {
    if (job.data) {
      setStages(job.data.hiringStages.map(({ name, isInterviewStage }) => ({ name, isInterviewStage })));
    }
  }, [job.data]);

  function applyUpdatedJob(updated: Job, message: string) {
    job.setData(updated);
    notify("success", message, `${updated.title} is now ${updated.status}`);
  }

  async function changeStatus(action: JobStatusAction) {
    setStatusError(null);
    try {
      const updated = await jobsApi.changeStatus(jobId, action);
      applyUpdatedJob(updated, `Job ${action} succeeded`);
      emails.jobStatusChanged(updated);
    } catch (failure) {
      setStatusError(failure);
      notifyError(failure, `Could not ${action} job`);
    }
  }

  async function deleteJob() {
    if (!window.confirm("Delete this job and its hiring stages?")) return;
    setStatusError(null);
    try {
      await jobsApi.remove(jobId);
      notify("success", "Job deleted");
      navigate("/recruiter/jobs");
    } catch (failure) {
      setStatusError(failure);
      notifyError(failure, "Could not delete job");
    }
  }

  async function saveDetails(values: JobFormValues) {
    setDetailsError(null);
    try {
      applyUpdatedJob(await jobsApi.update(jobId, jobFieldsFrom(values)), "Job details saved");
    } catch (failure) {
      setDetailsError(failure);
    }
  }

  async function saveStages() {
    setStagesError(null);
    try {
      applyUpdatedJob(await jobsApi.replaceHiringStages(jobId, stages), "Hiring stages replaced");
    } catch (failure) {
      setStagesError(failure);
    }
  }

  if (job.isLoading && !job.data) return <p className="muted">Loading…</p>;
  if (!job.data) return <ErrorPanel error={job.error} title="Could not load job" />;
  const current = job.data;

  return (
    <div>
      <div className="page-heading">
        <h1>
          {current.title} <StatusBadge status={current.status} />
        </h1>
      </div>
      <p className="muted small">
        id <code>{current.id}</code> · {humanize(current.employmentType)} · min {current.minExperience} yrs ·
        max applications {current.maxApplications ?? "unlimited"} · published {formatDateTime(current.publishedAt)} ·
        updated {formatDateTime(current.updatedAt)}
      </p>

      <section className="card">
        <h2>Status</h2>
        <div className="actions">
          {STATUS_ACTIONS.map(({ action, label, allowedFrom }) => (
            <button
              key={action}
              className={allowedFrom.includes(current.status) ? "" : "secondary"}
              onClick={() => changeStatus(action)}
              title={`Backend allows this from: ${allowedFrom.join(", ")}`}
            >
              {label}
            </button>
          ))}
          <button className="danger" onClick={deleteJob}>
            Delete job
          </button>
        </div>
        <p className="muted small">
          All actions stay clickable so you can check that the backend rejects illegal transitions (409
          CONFLICT_STATE). Highlighted buttons are the ones expected to succeed.
        </p>
        <ErrorPanel error={statusError} />
      </section>

      <JobApplicantsPanel job={current} />

      <section className="card">
        <h2>Hiring stages</h2>
        <StagePipeline stages={current.hiringStages} />
        <details>
          <summary>Replace stages (backend allows this only while the job is a draft)</summary>
          <HiringStagesEditor stages={stages} onChange={setStages} />
          <FieldMessages error={stagesError} field="hiringStages" />
          <ErrorPanel error={stagesError} />
          <button onClick={saveStages}>Save stages</button>
        </details>
      </section>

      <section className="card">
        <h2>Details</h2>
        <details>
          <summary>Edit job (backend rejects edits to closed jobs)</summary>
          <JobForm
            key={current.updatedAt}
            initialValues={jobFormValuesFrom(current)}
            error={detailsError}
            submitLabel="Save changes"
            onSubmit={saveDetails}
          >
            <ErrorPanel error={detailsError} />
          </JobForm>
        </details>
        <p className="pre-wrap">{current.description}</p>
        <p>
          <strong>Skills:</strong> {current.requiredSkills.join(", ") || "—"}
        </p>
      </section>
    </div>
  );
}
