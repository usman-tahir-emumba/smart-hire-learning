import { useState } from "react";
import { Link } from "react-router-dom";
import { jobsApi } from "../api/jobs";
import { useAuth } from "../auth/AuthContext";
import { ErrorPanel } from "../components/ErrorPanel";
import { Pagination } from "../components/Pagination";
import { StatusBadge } from "../components/StatusBadge";
import { formatDateTime, humanize } from "../formValues";
import { useLoader } from "../useLoader";

const PAGE_SIZE = 10;

export function JobBoardPage() {
  const { session, isRestoring } = useAuth();
  const [filters, setFilters] = useState({ title: "", skill: "", status: "" });
  const [offset, setOffset] = useState(0);
  const jobs = useLoader(
    () => jobsApi.search({ ...filters, limit: PAGE_SIZE, offset }),
    [filters.title, filters.skill, filters.status, offset, session?.account.id, isRestoring],
  );

  const update = (key: keyof typeof filters) => (event: { target: { value: string } }) => {
    setFilters((current) => ({ ...current, [key]: event.target.value }));
    setOffset(0);
  };

  return (
    <div>
      <h1>Job board</h1>
      <p className="muted small">
        Backend visibility: anonymous users and candidates only see published jobs; recruiters also see their own
        drafts and closed jobs. Currently viewing as{" "}
        <strong>{session ? `${session.account.role} ${session.account.email}` : "anonymous"}</strong>.
      </p>
      <div className="filters">
        <label>
          Title contains
          <input value={filters.title} onChange={update("title")} />
        </label>
        <label>
          Required skill
          <input value={filters.skill} onChange={update("skill")} placeholder="python" />
        </label>
        <label>
          Status
          <select value={filters.status} onChange={update("status")}>
            <option value="">any visible</option>
            <option>draft</option>
            <option>published</option>
            <option>closed</option>
          </select>
        </label>
      </div>
      <ErrorPanel error={jobs.error} title="Could not load jobs" />
      {jobs.isLoading && <p className="muted">Loading…</p>}
      {jobs.data && (
        <>
          <div className="job-list">
            {jobs.data.items.map((job) => (
              <Link
                key={job.id}
                className="job-card"
                to={session?.account.id === job.recruiterId ? `/recruiter/jobs/${job.id}` : `/jobs/${job.id}`}
              >
                <div className="job-card-heading">
                  <strong>{job.title}</strong> <StatusBadge status={job.status} />
                </div>
                <div className="muted small">
                  {humanize(job.employmentType)} · {job.minExperience}+ yrs · published {formatDateTime(job.publishedAt)}
                </div>
                <div className="skills">
                  {job.requiredSkills.map((skill) => (
                    <span key={skill} className="chip">
                      {skill}
                    </span>
                  ))}
                </div>
              </Link>
            ))}
            {jobs.data.items.length === 0 && <p className="muted">No jobs match.</p>}
          </div>
          <Pagination page={jobs.data} onOffsetChange={setOffset} />
        </>
      )}
    </div>
  );
}
