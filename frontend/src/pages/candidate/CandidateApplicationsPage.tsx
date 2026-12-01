import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { applicationsApi } from "../../api/applications";
import { jobsApi } from "../../api/jobs";
import { APPLICATION_STATUSES, type Application, type Job } from "../../api/types";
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

export function CandidateApplicationsPage() {
  const { notify, notifyError } = useNotifications();
  const emails = useEmailEvents();
  const [status, setStatus] = useState("");
  const [offset, setOffset] = useState(0);
  const [actionError, setActionError] = useState<unknown>(null);
  const [jobsById, setJobsById] = useState<Record<string, Job | null>>({});
  const applications = useLoader(
    () => applicationsApi.search({ status, limit: PAGE_SIZE, offset }),
    [status, offset],
  );

  useEffect(() => {
    const missing = (applications.data?.items ?? [])
      .map((application) => application.jobId)
      .filter((jobId) => !(jobId in jobsById));
    if (missing.length === 0) return;
    Promise.all(
      [...new Set(missing)].map((jobId) =>
        jobsApi.get(jobId).then(
          (job) => [jobId, job] as const,
          () => [jobId, null] as const,
        ),
      ),
    ).then((entries) => setJobsById((current) => ({ ...current, ...Object.fromEntries(entries) })));
  }, [applications.data, jobsById]);

  async function withdraw(application: Application) {
    if (!window.confirm("Withdraw this application?")) return;
    setActionError(null);
    try {
      const updated = await applicationsApi.act(application.id, "withdraw");
      applications.setData({
        ...applications.data!,
        items: applications.data!.items.map((item) => (item.id === updated.id ? updated : item)),
      });
      notify("success", "Application withdrawn");
      const job = jobsById[application.jobId];
      if (job) await emails.applicationWithdrawn(job);
    } catch (failure) {
      setActionError(failure);
      notifyError(failure, "Could not withdraw application");
    }
  }

  return (
    <div>
      <div className="page-heading">
        <h1>My applications</h1>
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
      <ErrorPanel error={actionError} title="Last action failed" />
      {applications.data && (
        <>
          {applications.data.items.length === 0 && (
            <p className="muted">
              No applications yet. <Link to="/jobs">Browse the job board</Link>.
            </p>
          )}
          {applications.data.items.map((application) => {
            const job = jobsById[application.jobId];
            return (
              <div className="card applicant" key={application.id}>
                <div className="applicant-header">
                  <div>
                    <Link to={`/jobs/${application.jobId}`}>
                      <strong>{job?.title ?? application.jobId}</strong>
                    </Link>{" "}
                    <StatusBadge status={application.status} />
                    <div className="muted small">
                      applied {formatDateTime(application.createdAt)} · updated {formatDateTime(application.updatedAt)}
                      {application.decidedAt && ` · decided ${formatDateTime(application.decidedAt)}`}
                    </div>
                  </div>
                  <button className="secondary" onClick={() => withdraw(application)}>
                    Withdraw
                  </button>
                </div>
                {job ? (
                  <StagePipeline
                    stages={job.hiringStages}
                    currentPosition={application.currentStage?.position}
                    applicationStatus={application.status}
                  />
                ) : (
                  <p className="muted small">Current stage: {application.currentStage.name}</p>
                )}
                {application.status === "rejected" && (
                  <p className="small">
                    <strong>Rejection reason:</strong>{" "}
                    {application.rejectionReason ?? <span className="muted">none given</span>}
                  </p>
                )}
                {application.stageHistory.length > 0 && (
                  <details>
                    <summary>Stage history</summary>
                    <ul className="small">
                      {application.stageHistory.map((change, index) => (
                        <li key={index}>
                          {formatDateTime(change.changedAt)}: {change.fromStage?.name ?? "—"} → {change.toStage.name} (
                          {change.status}){change.reason && `: "${change.reason}"`}
                        </li>
                      ))}
                    </ul>
                  </details>
                )}
              </div>
            );
          })}
          <Pagination page={applications.data} onOffsetChange={setOffset} />
        </>
      )}
    </div>
  );
}
