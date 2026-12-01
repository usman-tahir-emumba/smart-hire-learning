import { getJson, sendJson } from "./http";
import type { Page, Recruiter } from "./types";

export interface RecruiterRegistration {
  email: string;
  password: string;
  fullName: string;
  companyName?: string | null;
}

export type RecruiterChanges = Partial<Pick<Recruiter, "fullName" | "companyName">>;

export const recruitersApi = {
  register: (registration: RecruiterRegistration) =>
    sendJson<Recruiter>("POST", "/recruiters", registration, { authenticated: false }),
  list: (filters: { name?: string; companyName?: string; limit?: number; offset?: number }) =>
    getJson<Page<Recruiter>>("/recruiters", filters),
  get: (recruiterId: string) => getJson<Recruiter>(`/recruiters/${recruiterId}`),
  update: (recruiterId: string, changes: RecruiterChanges) =>
    sendJson<Recruiter>("PATCH", `/recruiters/${recruiterId}`, changes),
  remove: (recruiterId: string) => sendJson<void>("DELETE", `/recruiters/${recruiterId}`),
};
