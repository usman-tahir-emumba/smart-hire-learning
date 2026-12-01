import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { candidatesApi } from "../api/candidates";
import { recruitersApi } from "../api/recruiters";
import type { Candidate, Recruiter } from "../api/types";
import { useAuth, useSignedInSession } from "../auth/AuthContext";
import { ErrorPanel } from "../components/ErrorPanel";
import { Field } from "../components/Field";
import { formatDateTime, integerOrRawText, skillsFromText, textOrNull } from "../formValues";
import { useNotifications } from "../notifications/NotificationContext";
import { useLoader } from "../useLoader";

type Profile = Recruiter | Candidate;

function isCandidate(profile: Profile): profile is Candidate {
  return "skills" in profile;
}

function formFromProfile(profile: Profile) {
  return {
    fullName: profile.fullName,
    companyName: isCandidate(profile) ? "" : (profile.companyName ?? ""),
    phone: isCandidate(profile) ? (profile.phone ?? "") : "",
    headline: isCandidate(profile) ? (profile.headline ?? "") : "",
    experienceYears: isCandidate(profile) ? String(profile.experienceYears) : "",
    skills: isCandidate(profile) ? profile.skills.join(", ") : "",
    resumeUrl: isCandidate(profile) ? (profile.resumeUrl ?? "") : "",
  };
}

export function ProfilePage() {
  const { account } = useSignedInSession();
  const { signOut, refreshProfileName } = useAuth();
  const { notify } = useNotifications();
  const navigate = useNavigate();
  const isRecruiter = account.role === "recruiter";
  const profile = useLoader<Profile>(
    () => (isRecruiter ? recruitersApi.get(account.id) : candidatesApi.get(account.id)),
    [account.id, isRecruiter],
  );
  const [form, setForm] = useState(() => formFromProfile({ fullName: "" } as Recruiter));
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    if (profile.data) setForm(formFromProfile(profile.data));
  }, [profile.data]);

  const update = (key: keyof typeof form) => (event: { target: { value: string } }) =>
    setForm((current) => ({ ...current, [key]: event.target.value }));

  async function handleSave(event: FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      const saved = isRecruiter
        ? await recruitersApi.update(account.id, { fullName: form.fullName, companyName: textOrNull(form.companyName) })
        : await candidatesApi.update(account.id, {
            fullName: form.fullName,
            phone: textOrNull(form.phone),
            headline: textOrNull(form.headline),
            experienceYears: integerOrRawText(form.experienceYears),
            skills: skillsFromText(form.skills),
            resumeUrl: textOrNull(form.resumeUrl),
          });
      profile.setData(saved);
      await refreshProfileName();
      notify("success", "Profile saved");
    } catch (failure) {
      setError(failure);
    }
  }

  async function handleDelete() {
    if (!window.confirm("Delete your account permanently?")) return;
    setError(null);
    try {
      await (isRecruiter ? recruitersApi.remove(account.id) : candidatesApi.remove(account.id));
      notify("success", "Account deleted");
      signOut();
      navigate("/login");
    } catch (failure) {
      setError(failure);
    }
  }

  return (
    <div className="narrow">
      <h1>My profile</h1>
      <ErrorPanel error={profile.error} title="Could not load profile" />
      {profile.data && (
        <p className="muted small">
          {profile.data.email} · id <code>{profile.data.id}</code> · created {formatDateTime(profile.data.createdAt)} ·
          updated {formatDateTime(profile.data.updatedAt)}
        </p>
      )}
      <form className="card" onSubmit={handleSave} noValidate>
        <Field label="Full name" field="fullName" error={error}>
          <input value={form.fullName} onChange={update("fullName")} />
        </Field>
        {isRecruiter ? (
          <Field label="Company name" field="companyName" error={error}>
            <input value={form.companyName} onChange={update("companyName")} />
          </Field>
        ) : (
          <>
            <Field label="Headline" field="headline" error={error}>
              <input value={form.headline} onChange={update("headline")} />
            </Field>
            <Field label="Phone" field="phone" error={error}>
              <input value={form.phone} onChange={update("phone")} />
            </Field>
            <Field label="Years of experience" field="experienceYears" error={error}>
              <input value={form.experienceYears} onChange={update("experienceYears")} />
            </Field>
            <Field label="Skills" field="skills" error={error} hint="Comma separated">
              <input value={form.skills} onChange={update("skills")} />
            </Field>
            <Field label="Resume URL" field="resumeUrl" error={error}>
              <input value={form.resumeUrl} onChange={update("resumeUrl")} />
            </Field>
          </>
        )}
        <ErrorPanel error={error} />
        <div className="actions">
          <button type="submit">Save profile</button>
          <button type="button" className="danger" onClick={handleDelete}>
            Delete account
          </button>
        </div>
      </form>
    </div>
  );
}
