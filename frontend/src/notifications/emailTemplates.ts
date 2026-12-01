import type { Application, Job } from "../api/types";

export interface EmailMessage {
  to: string;
  subject: string;
  body: string;
}

interface Person {
  email: string;
  fullName: string;
}

const SIGNATURE = "\n\n— SmartHire";

export const emailTemplates = {
  welcome(person: Person, role: string): EmailMessage {
    return {
      to: person.email,
      subject: "Welcome to SmartHire",
      body: `Hi ${person.fullName},\n\nYour ${role} account has been created. You can now sign in with ${person.email}.${SIGNATURE}`,
    };
  },

  jobPublished(recruiter: Person, job: Job): EmailMessage {
    return {
      to: recruiter.email,
      subject: `Your job "${job.title}" is live`,
      body: `Hi ${recruiter.fullName},\n\n"${job.title}" was published at ${job.publishedAt ?? "now"} and is visible to candidates.\nHiring pipeline: ${job.hiringStages.map((stage) => stage.name).join(" → ")}${SIGNATURE}`,
    };
  },

  jobClosed(recruiter: Person, job: Job): EmailMessage {
    return {
      to: recruiter.email,
      subject: `Your job "${job.title}" is closed`,
      body: `Hi ${recruiter.fullName},\n\n"${job.title}" no longer accepts applications.${SIGNATURE}`,
    };
  },

  applicationReceivedForCandidate(candidate: Person, job: Job, application: Application): EmailMessage {
    return {
      to: candidate.email,
      subject: `Application received: ${job.title}`,
      body: `Hi ${candidate.fullName},\n\nWe received your application for "${job.title}".\nApplication id: ${application.id}\nCurrent stage: ${application.currentStage?.name ?? "—"}${SIGNATURE}`,
    };
  },

  newApplicationForRecruiter(recruiter: Person, candidate: Person, job: Job): EmailMessage {
    return {
      to: recruiter.email,
      subject: `New application for ${job.title}`,
      body: `Hi ${recruiter.fullName},\n\n${candidate.fullName} (${candidate.email}) applied to "${job.title}".${SIGNATURE}`,
    };
  },

  stageChanged(candidate: Person, job: Job, application: Application): EmailMessage {
    const stage = application.currentStage;
    const interviewNote = stage?.isInterviewStage ? "\nThis is an interview stage; the recruiter will contact you to schedule it." : "";
    return {
      to: candidate.email,
      subject: `Your application for ${job.title} moved to ${stage?.name ?? "the next stage"}`,
      body: `Hi ${candidate.fullName},\n\nGood news: your application for "${job.title}" is now in stage "${stage?.name ?? "?"}" (${stage?.position ?? "?"} of ${job.hiringStages.length}).${interviewNote}${SIGNATURE}`,
    };
  },

  hired(candidate: Person, job: Job): EmailMessage {
    return {
      to: candidate.email,
      subject: `Congratulations! You're hired for ${job.title}`,
      body: `Hi ${candidate.fullName},\n\nWe are delighted to let you know you have been hired for "${job.title}".${SIGNATURE}`,
    };
  },

  rejected(candidate: Person, job: Job, reason?: string): EmailMessage {
    return {
      to: candidate.email,
      subject: `Update on your application for ${job.title}`,
      body: `Hi ${candidate.fullName},\n\nThank you for applying to "${job.title}". We decided not to move forward with your application.${reason ? `\nReason: ${reason}` : ""}${SIGNATURE}`,
    };
  },

  withdrawnForRecruiter(recruiter: Person, candidate: Person, job: Job): EmailMessage {
    return {
      to: recruiter.email,
      subject: `Application withdrawn for ${job.title}`,
      body: `Hi ${recruiter.fullName},\n\n${candidate.fullName} (${candidate.email}) withdrew their application for "${job.title}".${SIGNATURE}`,
    };
  },
};
