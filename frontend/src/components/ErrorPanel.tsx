import { ApiError } from "../api/http";

export function ErrorPanel({ error, title }: { error: unknown; title?: string }) {
  if (!error) return null;
  if (!(error instanceof ApiError)) {
    return (
      <div className="error-panel">
        <strong>{title ?? "Error"}</strong>
        <div>{error instanceof Error ? error.message : String(error)}</div>
      </div>
    );
  }
  const detailEntries = Object.entries(error.details);
  return (
    <div className="error-panel" data-testid="error-panel">
      <div className="error-panel-heading">
        <strong>{title ?? "Backend returned an error"}</strong>
        <span className="error-code">
          {error.status === 0 ? "NETWORK" : `HTTP ${error.status}`} · {error.code}
        </span>
      </div>
      <div>{error.message}</div>
      {detailEntries.length > 0 && (
        <ul className="error-details">
          {detailEntries.map(([field, messages]) => (
            <li key={field}>
              <code>{field}</code>: {messages.join("; ")}
            </li>
          ))}
        </ul>
      )}
      <div className="muted small">
        {error.method} {error.path}
        {error.requestId && (
          <>
            {" · request id "}
            <code>{error.requestId}</code>
          </>
        )}
      </div>
    </div>
  );
}

export function FieldMessages({ error, field }: { error: unknown; field: string }) {
  if (!(error instanceof ApiError)) return null;
  const messages = Object.entries(error.details)
    .filter(([key]) => key === field || key.startsWith(`${field}.`))
    .flatMap(([key, keyMessages]) => keyMessages.map((message) => (key === field ? message : `${key}: ${message}`)));
  if (messages.length === 0) return null;
  return (
    <div className="field-error">
      {messages.map((message) => (
        <div key={message}>{message}</div>
      ))}
    </div>
  );
}
