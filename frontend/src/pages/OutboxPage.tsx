import { formatDateTime } from "../formValues";
import { useNotifications } from "../notifications/NotificationContext";

export function OutboxPage() {
  const { outbox, clearOutbox } = useNotifications();
  return (
    <div className="narrow-wide">
      <div className="page-heading">
        <h1>Email outbox</h1>
        <button className="secondary" onClick={clearOutbox} disabled={outbox.length === 0}>
          Clear
        </button>
      </div>
      <p className="muted small">
        Emails are simulated in the browser: each one triggers a toast and is logged to the developer console (look for{" "}
        <code>[email]</code>). This list resets when the page reloads.
      </p>
      {outbox.length === 0 && <p className="muted">No emails sent yet.</p>}
      {outbox.map((email) => (
        <article className="card email" key={email.id}>
          <div className="muted small">
            To <strong>{email.to}</strong> · {formatDateTime(email.sentAt)}
          </div>
          <h3>{email.subject}</h3>
          <pre className="email-body">{email.body}</pre>
        </article>
      ))}
    </div>
  );
}
