import { useState } from "react";
import { candidatesApi } from "../../api/candidates";
import { ErrorPanel } from "../../components/ErrorPanel";
import { Pagination } from "../../components/Pagination";
import { formatDateTime } from "../../formValues";
import { useLoader } from "../../useLoader";

const PAGE_SIZE = 20;

export function CandidateSearchPage() {
  const [filters, setFilters] = useState({ name: "", skill: "", minExperience: "" });
  const [offset, setOffset] = useState(0);
  const candidates = useLoader(
    () => candidatesApi.search({ ...filters, limit: PAGE_SIZE, offset }),
    [filters.name, filters.skill, filters.minExperience, offset],
  );

  const update = (key: keyof typeof filters) => (event: { target: { value: string } }) => {
    setFilters((current) => ({ ...current, [key]: event.target.value }));
    setOffset(0);
  };

  return (
    <div>
      <h1>Find candidates</h1>
      <div className="filters">
        <label>
          Name contains
          <input value={filters.name} onChange={update("name")} />
        </label>
        <label>
          Has skill
          <input value={filters.skill} onChange={update("skill")} placeholder="python" />
        </label>
        <label>
          Min. experience
          <input value={filters.minExperience} onChange={update("minExperience")} placeholder="try -1 or abc" />
        </label>
      </div>
      <ErrorPanel error={candidates.error} title="Search failed" />
      {candidates.data && (
        <>
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Email</th>
                <th>Headline</th>
                <th>Experience</th>
                <th>Skills</th>
                <th>Resume</th>
                <th>Registered</th>
              </tr>
            </thead>
            <tbody>
              {candidates.data.items.map((candidate) => (
                <tr key={candidate.id}>
                  <td>{candidate.fullName}</td>
                  <td>{candidate.email}</td>
                  <td>{candidate.headline ?? "—"}</td>
                  <td>{candidate.experienceYears} yrs</td>
                  <td>{candidate.skills.join(", ")}</td>
                  <td>
                    {candidate.resumeUrl ? (
                      <a href={candidate.resumeUrl} target="_blank" rel="noreferrer">
                        link
                      </a>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td>{formatDateTime(candidate.createdAt)}</td>
                </tr>
              ))}
              {candidates.data.items.length === 0 && (
                <tr>
                  <td colSpan={7} className="muted">
                    No candidates match.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
          <Pagination page={candidates.data} onOffsetChange={setOffset} />
        </>
      )}
    </div>
  );
}
