import { getJson, sendJson } from "./http";
import type { Application, Page } from "./types";

export const APPLICATIONS_CONTRACT_IS_ASSUMED = true;

export interface ApplicationSearchFilters {
  jobId?: string;
  status?: string;
  limit?: number;
  offset?: number;
}

export type RecruiterApplicationAction = "advance" | "reject" | "hire";
export type CandidateApplicationAction = "withdraw";

export const applicationsApi = {
  submit: (jobId: string, coverLetter?: string) =>
    sendJson<Application>("POST", "/applications", { jobId, coverLetter: coverLetter || undefined }),
  search: (filters: ApplicationSearchFilters) => getJson<Page<Application>>("/applications", { ...filters }),
  get: (applicationId: string) => getJson<Application>(`/applications/${applicationId}`),
  act: (
    applicationId: string,
    action: RecruiterApplicationAction | CandidateApplicationAction,
    reason?: string,
  ) =>
    sendJson<Application>(
      "POST",
      `/applications/${applicationId}/${action}`,
      reason ? { reason } : undefined,
    ),
};
