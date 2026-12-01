import { getJson, sendJson } from "./http";
import type { Candidate, Page } from "./types";

export interface CandidateProfileFields {
  fullName: string;
  phone?: string | null;
  headline?: string | null;
  experienceYears?: number | string;
  skills?: string[];
  resumeUrl?: string | null;
}

export interface CandidateRegistration extends CandidateProfileFields {
  email: string;
  password: string;
}

export interface CandidateSearchFilters {
  skill?: string;
  name?: string;
  minExperience?: string;
  limit?: number;
  offset?: number;
}

export const candidatesApi = {
  register: (registration: CandidateRegistration) =>
    sendJson<Candidate>("POST", "/candidates", registration, { authenticated: false }),
  search: (filters: CandidateSearchFilters) => getJson<Page<Candidate>>("/candidates", { ...filters }),
  get: (candidateId: string) => getJson<Candidate>(`/candidates/${candidateId}`),
  update: (candidateId: string, changes: Partial<CandidateProfileFields>) =>
    sendJson<Candidate>("PATCH", `/candidates/${candidateId}`, changes),
  remove: (candidateId: string) => sendJson<void>("DELETE", `/candidates/${candidateId}`),
};
