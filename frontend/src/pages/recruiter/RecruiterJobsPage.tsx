import { useState } from "react";
import { Link } from "react-router-dom";
import { jobsApi } from "../../api/jobs";
import { JOB_STATUSES } from "../../api/types";
import { useSignedInSession } from "../../auth/AuthContext";
import { ErrorPanel } from "../../components/ErrorPanel";
import { Pagination } from "../../components/Pagination";
import { StatusBadge } from "../../components/StatusBadge";
import { formatDateTime, humanize } from "../../formValues";
import { useLoader } from "../../useLoader";

const PAGE_SIZE = 10;

export function RecruiterJobsPage() {
  const { account } = useSignedInSession();
  const [status, setStatus] = useState("");
  const [title, setTitle] = useState("");
  const [offset, setOffset] = useState(0);
  const jobs = useLoader(
    () => jobsApi.search({ recruiterId: account.id, status, title, limit: PAGE_SIZE, offset }),
    [account.id, status, title, offset],
  );

  return (
    <div>
      <div className="page-heading">
        <h1>My jobs</h1>
        <Link className="button" to="/recruiter/jobs/new">
          + Post a job
        </Link>
      </div>
      <div className="filters">
        <label>
          Status
          <select
            value={status}
            onChange={(event) => {
              setStatus(event.target.value);
              setOffset(0);
            }}
          >
            <option value="">any</option>
            {JOB_STATUSES.map((option) => (
              <option key={option}>{option}</option>
            ))}
            <option value="archived">archived (invalid, for testing)</option>
          </select>
        </label>
        <label>
          Title contains
          <input
            value={title}
            onChange={(event) => {
              setTitle(event.target.value);
              setOffset(0);
            }}
          />
        </label>
      </div>
      <ErrorPanel error={jobs.error} title="Could not load jobs" />
      {jobs.isLoading && <p className="muted">Loading…</p>}
      {jobs.data && (
        <>
          <table>
            <thead>
              <tr>
                <th>Title</th>
                <th>Status</th>
                <th>Type</th>
                <th>Skills</th>
                <th>Stages</th>
                <th>Updated</th>
              </tr>
            </thead>
            <tbody>
              {jobs.data.items.map((job) => (
                <tr key={job.id}>
                  <td>
                    <Link to={`/recruiter/jobs/${job.id}`}>{job.title}</Link>
                  </td>
                  <td>
                    <StatusBadge status={job.status} />
                  </td>
                  <td>{humanize(job.employmentType)}</td>
                  <td>{job.requiredSkills.join(", ")}</td>
                  <td>{job.hiringStages.length}</td>
                  <td>{formatDateTime(job.updatedAt)}</td>
                </tr>
              ))}
              {jobs.data.items.length === 0 && (
                <tr>
                  <td colSpan={6} className="muted">
                    No jobs match. <Link to="/recruiter/jobs/new">Post one</Link>.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
          <Pagination page={jobs.data} onOffsetChange={setOffset} />
        </>
      )}
    </div>
  );
}
