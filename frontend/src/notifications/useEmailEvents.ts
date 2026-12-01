import { useCallback, useMemo } from "react";
import { candidatesApi } from "../api/candidates";
import { recruitersApi } from "../api/recruiters";
import type { Application, Job } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { emailTemplates, type EmailMessage } from "./emailTemplates";
import { useNotifications } from "./NotificationContext";

interface Person {
  email: string;
  fullName: string;
}

async function lookUpRecruiter(recruiterId: string): Promise<Person> {
  try {
    return await recruitersApi.get(recruiterId);
  } catch {
    return { email: `recruiter:${recruiterId}`, fullName: "Recruiter" };
  }
}

async function lookUpCandidate(candidateId: string): Promise<Person> {
  try {
    return await candidatesApi.get(candidateId);
  } catch {
    return { email: `candidate:${candidateId}`, fullName: "Candidate" };
  }
}

export function useEmailEvents() {
  const { sendSimulatedEmail } = useNotifications();
  const { session } = useAuth();

  const signedInPerson = useMemo<Person | null>(
    () => (session ? { email: session.account.email, fullName: session.fullName } : null),
    [session],
  );

  const send = useCallback((message: EmailMessage) => sendSimulatedEmail(message), [sendSimulatedEmail]);

  return useMemo(
    () => ({
      welcome: (person: Person, role: string) => send(emailTemplates.welcome(person, role)),

      jobStatusChanged: (job: Job) => {
        if (!signedInPerson) return;
        if (job.status === "published") send(emailTemplates.jobPublished(signedInPerson, job));
        if (job.status === "closed") send(emailTemplates.jobClosed(signedInPerson, job));
      },

      applicationSubmitted: async (job: Job, application: Application) => {
        if (!signedInPerson) return;
        send(emailTemplates.applicationReceivedForCandidate(signedInPerson, job, application));
        send(emailTemplates.newApplicationForRecruiter(await lookUpRecruiter(job.recruiterId), signedInPerson, job));
      },

      applicationWithdrawn: async (job: Job) => {
        if (!signedInPerson) return;
        send(emailTemplates.withdrawnForRecruiter(await lookUpRecruiter(job.recruiterId), signedInPerson, job));
      },

      applicationChangedByRecruiter: async (job: Job, application: Application, reason?: string) => {
        const candidate = await lookUpCandidate(application.candidateId);
        if (application.status === "hired") send(emailTemplates.hired(candidate, job));
        else if (application.status === "rejected") send(emailTemplates.rejected(candidate, job, reason));
        else send(emailTemplates.stageChanged(candidate, job, application));
      },
    }),
    [send, signedInPerson],
  );
}
