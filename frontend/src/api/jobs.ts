import { getJson, sendJson } from "./http";
import type { EmploymentType, HiringStageInput, Job, Page } from "./types";

export interface JobFields {
  title: string;
  description: string;
  employmentType: EmploymentType | "";
  requiredSkills: string[];
  minExperience: number | string;
  maxApplications: number | string | null;
}

export interface JobCreation extends JobFields {
  hiringStages?: HiringStageInput[];
}

export interface JobSearchFilters {
  status?: string;
  skill?: string;
  title?: string;
  recruiterId?: string;
  limit?: number;
  offset?: number;
}

export type JobStatusAction = "publish" | "close" | "reopen";

export const jobsApi = {
  search: (filters: JobSearchFilters) => getJson<Page<Job>>("/jobs", { ...filters }),
  get: (jobId: string) => getJson<Job>(`/jobs/${jobId}`),
  create: (job: JobCreation) => sendJson<Job>("POST", "/jobs", job),
  update: (jobId: string, changes: Partial<JobFields>) => sendJson<Job>("PATCH", `/jobs/${jobId}`, changes),
  replaceHiringStages: (jobId: string, hiringStages: HiringStageInput[]) =>
    sendJson<Job>("PUT", `/jobs/${jobId}/hiring-stages`, { hiringStages }),
  changeStatus: (jobId: string, action: JobStatusAction) => sendJson<Job>("POST", `/jobs/${jobId}/${action}`),
  remove: (jobId: string) => sendJson<void>("DELETE", `/jobs/${jobId}`),
};
