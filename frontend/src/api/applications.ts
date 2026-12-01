import { getJson, requestJsonWithHeaders, sendJson } from "./http";
import type { Application, Page } from "./types";

export const APPLICATIONS_CONTRACT_IS_ASSUMED = false;

export interface SubmittedApplication {
  application: Application;
  replayed: boolean;
}

async function submitApplication(
  jobId: string,
  coverLetter?: string,
  idempotencyKey?: string,
): Promise<SubmittedApplication> {
  const response = await requestJsonWithHeaders<Application>({
    method: "POST",
    path: "/applications",
    body: JSON.stringify({ jobId, coverLetter: coverLetter || undefined }),
    contentType: "application/json",
    headers: idempotencyKey ? { "Idempotency-Key": idempotencyKey } : undefined,
  });
  return { application: response.body, replayed: response.headers["idempotent-replayed"] === "true" };
}

export interface ApplicationSearchFilters {
  jobId?: string;
  status?: string;
  limit?: number;
  offset?: number;
}

export type RecruiterApplicationAction = "advance" | "reject" | "hire";
export type CandidateApplicationAction = "withdraw";

export const applicationsApi = {
  submit: submitApplication,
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
