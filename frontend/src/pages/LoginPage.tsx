import { useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { ErrorPanel } from "../components/ErrorPanel";
import { Field } from "../components/Field";
import { useNotifications } from "../notifications/NotificationContext";

export function LoginPage() {
  const { signIn, session } = useAuth();
  const { notify } = useNotifications();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setIsSubmitting(true);
    try {
      const signedIn = await signIn(email, password);
      notify("success", `Signed in as ${signedIn.account.email}`, `Role: ${signedIn.account.role}`);
      const from = (location.state as { from?: string } | null)?.from;
      navigate(from ?? (signedIn.account.role === "recruiter" ? "/recruiter/jobs" : "/jobs"), { replace: true });
    } catch (failure) {
      setError(failure);
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="narrow">
      <h1>Sign in</h1>
      {session && (
        <p className="muted">
          Already signed in as {session.account.email}. Signing in again replaces the current session.
        </p>
      )}
      <form className="card" onSubmit={handleSubmit} noValidate>
        <Field label="Email" field="username" error={error}>
          <input value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="username" />
        </Field>
        <Field label="Password" field="password" error={error}>
          <input
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            autoComplete="current-password"
          />
        </Field>
        <ErrorPanel error={error} title="Sign-in failed" />
        <button type="submit" disabled={isSubmitting}>
          {isSubmitting ? "Signing in…" : "Sign in"}
        </button>
        <p className="muted small">
          No client-side validation: empty or malformed values go straight to <code>POST /auth/token</code> so you
          can see the backend's response.
        </p>
      </form>
      <p>
        No account? <Link to="/register">Register as a recruiter or candidate</Link>
      </p>
    </div>
  );
}
