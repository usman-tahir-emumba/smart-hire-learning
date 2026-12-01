import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { applicationsApi } from "../api/applications";
import { jobsApi } from "../api/jobs";
import type { Application, Job } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { AssumedContractNotice } from "../components/AssumedContractNotice";
import { ErrorPanel, FieldMessages } from "../components/ErrorPanel";
import { StagePipeline } from "../components/StagePipeline";
import { StatusBadge } from "../components/StatusBadge";
import { formatDateTime, humanize } from "../formValues";
import { useNotifications } from "../notifications/NotificationContext";
import { useEmailEvents } from "../notifications/useEmailEvents";
import { useLoader } from "../useLoader";

export function JobDetailPage() {
  const { jobId = "" } = useParams();
  const { session } = useAuth();
  const job = useLoader(() => jobsApi.get(jobId), [jobId, session?.account.id]);

  if (job.isLoading && !job.data) return <p className="muted">Loading…</p>;
  if (!job.data) return <ErrorPanel error={job.error} title="Could not load job" />;
  const current = job.data;

  return (
    <div className="narrow-wide">
      <p>
        <Link to="/jobs">← Job board</Link>
      </p>
      <h1>
        {current.title} <StatusBadge status={current.status} />
      </h1>
      <p className="muted small">
        {humanize(current.employmentType)} · {current.minExperience}+ yrs experience · published{" "}
        {formatDateTime(current.publishedAt)} · job <code>{current.id}</code>
      </p>
      <section className="card">
        <p className="pre-wrap">{current.description}</p>
        <div className="skills">
          {current.requiredSkills.map((skill) => (
            <span key={skill} className="chip">
              {skill}
            </span>
          ))}
        </div>
        <h3>Hiring process</h3>
        <StagePipeline stages={current.hiringStages} />
      </section>
      {!session && (
        <p className="card">
          <Link to="/login">Sign in</Link> as a candidate to apply.
        </p>
      )}
      {session?.account.role === "candidate" && <ApplySection job={current} />}
      {session?.account.role === "recruiter" && (
        <p className="muted">Recruiters cannot apply. Sign in as a candidate to test the application flow.</p>
      )}
    </div>
  );
}

function ApplySection({ job }: { job: Job }) {
  const { notify } = useNotifications();
  const emails = useEmailEvents();
  const [coverLetter, setCoverLetter] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const existing = useLoader(() => applicationsApi.search({ jobId: job.id, limit: 1 }), [job.id]);
  const [submitted, setSubmitted] = useState<Application | null>(null);
  const application = submitted ?? existing.data?.items[0] ?? null;

  async function apply() {
    setError(null);
    setIsSubmitting(true);
    try {
      const created = await applicationsApi.submit(job.id, coverLetter);
      setSubmitted(created);
      notify("success", "Application submitted", `Stage: ${created.currentStage?.name ?? "—"}`);
      await emails.applicationSubmitted(job, created);
    } catch (failure) {
      setError(failure);
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <section className="card">
      <h2>Apply</h2>
      <AssumedContractNotice />
      {application && (
        <div className="notice">
          You applied on {formatDateTime(application.createdAt)}. Status <StatusBadge status={application.status} />.{" "}
          <Link to="/applications">Track it in My applications</Link>.
          <StagePipeline
            stages={job.hiringStages}
            currentPosition={application.currentStage?.position}
            applicationStatus={application.status}
          />
        </div>
      )}
      <label className="field">
        <span className="field-label">
          Cover letter <code className="muted small">coverLetter</code>
        </span>
        <textarea rows={4} value={coverLetter} onChange={(event) => setCoverLetter(event.target.value)} />
        <FieldMessages error={error} field="coverLetter" />
      </label>
      <ErrorPanel error={error} title="Application rejected by backend" />
      <button onClick={apply} disabled={isSubmitting}>
        {isSubmitting ? "Submitting…" : application ? "Apply again (tests duplicate rule)" : "Apply"}
      </button>
    </section>
  );
}
