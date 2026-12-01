import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { candidatesApi } from "../api/candidates";
import { recruitersApi } from "../api/recruiters";
import type { UserRole } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { ErrorPanel } from "../components/ErrorPanel";
import { Field } from "../components/Field";
import { integerOrRawText, skillsFromText, textOrNull } from "../formValues";
import { describeError, useNotifications } from "../notifications/NotificationContext";
import { useEmailEvents } from "../notifications/useEmailEvents";

const EMPTY_FORM = {
  email: "",
  password: "",
  fullName: "",
  companyName: "",
  phone: "",
  headline: "",
  experienceYears: "",
  skills: "",
  resumeUrl: "",
};

export function RegisterPage() {
  const [role, setRole] = useState<UserRole>("candidate");
  const [form, setForm] = useState(EMPTY_FORM);
  const [error, setError] = useState<unknown>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const { signIn } = useAuth();
  const { notify } = useNotifications();
  const emails = useEmailEvents();
  const navigate = useNavigate();

  const update = (key: keyof typeof EMPTY_FORM) => (event: { target: { value: string } }) =>
    setForm((current) => ({ ...current, [key]: event.target.value }));

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setIsSubmitting(true);
    try {
      const created =
        role === "recruiter"
          ? await recruitersApi.register({
              email: form.email,
              password: form.password,
              fullName: form.fullName,
              companyName: textOrNull(form.companyName),
            })
          : await candidatesApi.register({
              email: form.email,
              password: form.password,
              fullName: form.fullName,
              phone: textOrNull(form.phone),
              headline: textOrNull(form.headline),
              experienceYears: integerOrRawText(form.experienceYears),
              skills: skillsFromText(form.skills),
              resumeUrl: textOrNull(form.resumeUrl),
            });
      notify("success", `${role} registered`, `id ${created.id}, stored email ${created.email}`);
      emails.welcome(created, role);
      try {
        const signedIn = await signIn(form.email, form.password);
        navigate(signedIn.account.role === "recruiter" ? "/recruiter/jobs" : "/jobs");
      } catch (signInFailure) {
        notify("error", "Registered, but automatic sign-in failed", describeError(signInFailure));
        navigate("/login");
      }
    } catch (failure) {
      setError(failure);
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="narrow">
      <h1>Register</h1>
      <div className="segmented">
        {(["candidate", "recruiter"] as const).map((option) => (
          <button
            key={option}
            type="button"
            className={role === option ? "" : "secondary"}
            onClick={() => {
              setRole(option);
              setError(null);
            }}
          >
            {option === "candidate" ? "I'm a candidate" : "I'm a recruiter"}
          </button>
        ))}
      </div>
      <form className="card" onSubmit={handleSubmit} noValidate>
        <Field label="Email" field="email" error={error}>
          <input value={form.email} onChange={update("email")} autoComplete="email" />
        </Field>
        <Field label="Password" field="password" error={error} hint="Backend requires 8–128 characters">
          <input type="password" value={form.password} onChange={update("password")} autoComplete="new-password" />
        </Field>
        <Field label="Full name" field="fullName" error={error}>
          <input value={form.fullName} onChange={update("fullName")} />
        </Field>
        {role === "recruiter" ? (
          <Field label="Company name" field="companyName" error={error}>
            <input value={form.companyName} onChange={update("companyName")} />
          </Field>
        ) : (
          <>
            <Field label="Headline" field="headline" error={error}>
              <input value={form.headline} onChange={update("headline")} placeholder="Backend engineer" />
            </Field>
            <Field label="Phone" field="phone" error={error}>
              <input value={form.phone} onChange={update("phone")} />
            </Field>
            <Field label="Years of experience" field="experienceYears" error={error}>
              <input value={form.experienceYears} onChange={update("experienceYears")} placeholder="0" />
            </Field>
            <Field label="Skills" field="skills" error={error} hint="Comma separated; backend normalizes case">
              <input value={form.skills} onChange={update("skills")} placeholder="Python, PostgreSQL" />
            </Field>
            <Field label="Resume URL" field="resumeUrl" error={error}>
              <input value={form.resumeUrl} onChange={update("resumeUrl")} placeholder="https://…" />
            </Field>
          </>
        )}
        <ErrorPanel error={error} title="Registration failed" />
        <button type="submit" disabled={isSubmitting}>
          {isSubmitting ? "Registering…" : `Register ${role}`}
        </button>
      </form>
      <p>
        Have an account? <Link to="/login">Sign in</Link>
      </p>
    </div>
  );
}
