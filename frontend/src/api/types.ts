export type UserRole = "recruiter" | "candidate";

export interface Account {
  id: string;
  email: string;
  role: UserRole;
}

export interface AccessTokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
}

export interface Page<Item> {
  items: Item[];
  total: number;
  limit: number;
  offset: number;
}

export interface Recruiter {
  id: string;
  email: string;
  fullName: string;
  companyName: string | null;
  createdAt: string;
  updatedAt: string;
}

export interface Candidate {
  id: string;
  email: string;
  fullName: string;
  phone: string | null;
  headline: string | null;
  experienceYears: number;
  skills: string[];
  resumeUrl: string | null;
  createdAt: string;
  updatedAt: string;
}

export const JOB_STATUSES = ["draft", "processing", "published", "failed", "closed"] as const;
export type JobStatus = (typeof JOB_STATUSES)[number];

export const EMPLOYMENT_TYPES = ["full_time", "part_time", "contract", "internship"] as const;
export type EmploymentType = (typeof EMPLOYMENT_TYPES)[number];

export interface HiringStage {
  position: number;
  name: string;
  isInterviewStage: boolean;
}

export interface HiringStageInput {
  name: string;
  isInterviewStage: boolean;
}

export const DESCRIPTION_SECTION_KINDS = ["overview", "requirement", "responsibility", "benefit"] as const;
export type DescriptionSectionKind = (typeof DESCRIPTION_SECTION_KINDS)[number];

export interface DescriptionSection {
  position: number;
  kind: DescriptionSectionKind;
  content: string;
}

export interface Job {
  id: string;
  recruiterId: string;
  title: string;
  description: string;
  status: JobStatus;
  employmentType: EmploymentType;
  requiredSkills: string[];
  minExperience: number;
  maxApplications: number | null;
  hiringStages: HiringStage[];
  publishedAt: string | null;
  publicationError: string | null;
  extractedSkills: string[];
  keywords: string[];
  descriptionSections: DescriptionSection[];
  createdAt: string;
  updatedAt: string;
}

export const APPLICATION_STATUSES = ["active", "hired", "rejected", "withdrawn"] as const;
export type ApplicationStatus = (typeof APPLICATION_STATUSES)[number];

export interface ApplicationStageChange {
  fromStage: HiringStage | null;
  toStage: HiringStage;
  status: ApplicationStatus;
  reason: string | null;
  changedAt: string;
}

export interface Application {
  id: string;
  jobId: string;
  candidateId: string;
  status: ApplicationStatus;
  currentStage: HiringStage;
  coverLetter: string | null;
  rejectionReason: string | null;
  stageHistory: ApplicationStageChange[];
  decidedAt: string | null;
  createdAt: string;
  updatedAt: string;
}
