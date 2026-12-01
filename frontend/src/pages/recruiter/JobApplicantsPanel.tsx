import { useEffect, useState } from "react";
import { applicationsApi, type RecruiterApplicationAction } from "../../api/applications";
import { candidatesApi } from "../../api/candidates";
import { APPLICATION_STATUSES, type Application, type Candidate, type Job } from "../../api/types";
import { AssumedContractNotice } from "../../components/AssumedContractNotice";
import { ErrorPanel } from "../../components/ErrorPanel";
import { Pagination } from "../../components/Pagination";
import { StagePipeline } from "../../components/StagePipeline";
import { StatusBadge } from "../../components/StatusBadge";
import { formatDateTime } from "../../formValues";
import { useNotifications } from "../../notifications/NotificationContext";
import { useEmailEvents } from "../../notifications/useEmailEvents";
import { useLoader } from "../../useLoader";

const PAGE_SIZE = 20;

function isAtFinalStage(job: Job, application: Application): boolean {
  const lastPosition = job.hiringStages[job.hiringStages.length - 1]?.position;
  return application.currentStage?.position === lastPosition;
}

export function JobApplicantsPanel({ job }: { job: Job }) {
  const { notify, notifyError } = useNotifications();
  const emails = useEmailEvents();
  const [status, setStatus] = useState("");
  const [offset, setOffset] = useState(0);
  const [actionError, setActionError] = useState<unknown>(null);
  const [candidatesById, setCandidatesById] = useState<Record<string, Candidate | null>>({});
  const applications = useLoader(
    () => applicationsApi.search({ jobId: job.id, status, limit: PAGE_SIZE, offset }),
    [job.id, status, offset],
  );

  useEffect(() => {
    const missing = (applications.data?.items ?? [])
      .map((application) => application.candidateId)
      .filter((candidateId) => !(candidateId in candidatesById));
    if (missing.length === 0) return;
    Promise.all(
      [...new Set(missing)].map((candidateId) =>
        candidatesApi.get(candidateId).then(
          (candidate) => [candidateId, candidate] as const,
          () => [candidateId, null] as const,
        ),
      ),
    ).then((entries) => setCandidatesById((current) => ({ ...current, ...Object.fromEntries(entries) })));
  }, [applications.data, candidatesById]);

  async function act(application: Application, action: RecruiterApplicationAction) {
    const reason = action === "reject" ? (window.prompt("Rejection reason (optional)") ?? undefined) : undefined;
    setActionError(null);
    try {
      const updated = await applicationsApi.act(application.id, action, reason);
      applications.setData({
        ...applications.data!,
        items: applications.data!.items.map((item) => (item.id === updated.id ? updated : item)),
      });
      notify(
        "success",
        `Application ${action} succeeded`,
        `${updated.status}${updated.currentStage ? ` · stage ${updated.currentStage.name}` : ""}`,
      );
      await emails.applicationChangedByRecruiter(job, updated, reason);
    } catch (failure) {
      setActionError(failure);
      notifyError(failure, `Could not ${action} application`);
    }
  }

  return (
    <section className="card">
      <div className="page-heading">
        <h2>Applicants</h2>
        <label className="inline">
          Status
          <select
            value={status}
            onChange={(event) => {
              setStatus(event.target.value);
              setOffset(0);
            }}
          >
            <option value="">any</option>
            {APPLICATION_STATUSES.map((option) => (
              <option key={option}>{option}</option>
            ))}
          </select>
        </label>
        <button className="secondary" onClick={applications.reload}>
          Refresh
        </button>
      </div>
      <AssumedContractNotice />
      <ErrorPanel error={applications.error} title="Could not load applications" />
      <ErrorPanel error={actionError} title="Last application action failed" />
      {applications.data && (
        <>
          {applications.data.items.length === 0 && <p className="muted">No applications yet.</p>}
          {applications.data.items.map((application) => {
            const candidate = candidatesById[application.candidateId];
            const isActive = application.status === "active";
            const atFinalStage = isAtFinalStage(job, application);
            return (
              <div className="applicant" key={application.id}>
                <div className="applicant-header">
                  <div>
                    <strong>{candidate?.fullName ?? application.candidateId}</strong>{" "}
                    <span className="muted">{candidate?.email}</span> <StatusBadge status={application.status} />
                    {candidate && (
                      <div className="muted small">
                        {candidate.headline ?? "—"} · {candidate.experienceYears} yrs · {candidate.skills.join(", ")}
                      </div>
                    )}
                    <div className="muted small">
                      applied {formatDateTime(application.createdAt)} · application <code>{application.id}</code>
                    </div>
                  </div>
                  <div className="actions">
                    <button
                      className={isActive && !atFinalStage ? "" : "secondary"}
                      onClick={() => act(application, "advance")}
                    >
                      Advance stage
                    </button>
                    <button className={isActive && atFinalStage ? "" : "secondary"} onClick={() => act(application, "hire")}>
                      Hire
                    </button>
                    <button className="danger" onClick={() => act(application, "reject")}>
                      Reject
                    </button>
                  </div>
                </div>
                <StagePipeline
                  stages={job.hiringStages}
                  currentPosition={application.currentStage?.position}
                  applicationStatus={application.status}
                />
                {application.coverLetter && <p className="pre-wrap small">{application.coverLetter}</p>}
              </div>
            );
          })}
          <Pagination page={applications.data} onOffsetChange={setOffset} />
        </>
      )}
    </section>
  );
}
