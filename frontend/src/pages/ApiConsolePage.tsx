import { useState, type FormEvent } from "react";
import { API_BASE_PATH, sendRawRequest, type RawResponse } from "../api/http";
import { useAuth } from "../auth/AuthContext";
import { ErrorPanel } from "../components/ErrorPanel";

const METHODS = ["GET", "POST", "PATCH", "PUT", "DELETE"];

const PRESETS: { label: string; method: string; path: string; body: string }[] = [
  { label: "Readiness", method: "GET", path: "/health/ready", body: "" },
  { label: "Who am I", method: "GET", path: "/auth/me", body: "" },
  { label: "Malformed JSON", method: "POST", path: "/candidates", body: '{"email": "broken@example.com",' },
  { label: "Non-UUID id", method: "GET", path: "/jobs/not-a-uuid", body: "" },
  { label: "Unknown status filter", method: "GET", path: "/jobs?status=publishd", body: "" },
  { label: "Unknown route", method: "GET", path: "/does-not-exist", body: "" },
  {
    label: "Duplicate stages",
    method: "POST",
    path: "/jobs",
    body: JSON.stringify(
      {
        title: "Duplicate stage test",
        description: "x",
        employmentType: "full_time",
        hiringStages: [{ name: "Applied" }, { name: "applied" }],
      },
      null,
      2,
    ),
  },
];

export function ApiConsolePage() {
  const { session } = useAuth();
  const [method, setMethod] = useState("GET");
  const [path, setPath] = useState("/health/ready");
  const [body, setBody] = useState("");
  const [authenticated, setAuthenticated] = useState(true);
  const [response, setResponse] = useState<RawResponse | null>(null);
  const [error, setError] = useState<unknown>(null);

  async function handleSend(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setResponse(null);
    try {
      setResponse(
        await sendRawRequest({
          method,
          path: path.startsWith("/") ? path : `/${path}`,
          body: body && method !== "GET" ? body : undefined,
          contentType: body && method !== "GET" ? "application/json" : undefined,
          authenticated,
        }),
      );
    } catch (failure) {
      setError(failure);
    }
  }

  return (
    <div className="narrow-wide">
      <h1>API console</h1>
      <p className="muted small">
        Sends raw requests through the dev proxy (<code>{API_BASE_PATH}</code> → backend). The body is sent exactly as
        typed, so you can test malformed input.
      </p>
      <div className="presets">
        {PRESETS.map((preset) => (
          <button
            key={preset.label}
            className="secondary"
            onClick={() => {
              setMethod(preset.method);
              setPath(preset.path);
              setBody(preset.body);
            }}
          >
            {preset.label}
          </button>
        ))}
      </div>
      <form className="card" onSubmit={handleSend}>
        <div className="request-line">
          <select value={method} onChange={(event) => setMethod(event.target.value)}>
            {METHODS.map((option) => (
              <option key={option}>{option}</option>
            ))}
          </select>
          <input value={path} onChange={(event) => setPath(event.target.value)} />
          <button type="submit">Send</button>
        </div>
        <label className="inline">
          <input type="checkbox" checked={authenticated} onChange={(event) => setAuthenticated(event.target.checked)} />
          Send bearer token {session ? `(${session.account.email})` : "(not signed in)"}
        </label>
        <textarea
          rows={8}
          className="mono"
          placeholder="JSON body"
          value={body}
          onChange={(event) => setBody(event.target.value)}
        />
      </form>
      <ErrorPanel error={error} />
      {response && (
        <section className="card">
          <h3>
            HTTP {response.status} <span className="muted small">{response.durationMs} ms</span>
          </h3>
          {response.requestId && (
            <p className="muted small">
              X-Request-ID <code>{response.requestId}</code>
            </p>
          )}
          <pre className="mono response-body">
            {typeof response.parsedBody === "string" || response.parsedBody === null
              ? response.bodyText || "(empty body)"
              : JSON.stringify(response.parsedBody, null, 2)}
          </pre>
          <details>
            <summary>Response headers</summary>
            <pre className="mono">{JSON.stringify(response.headers, null, 2)}</pre>
          </details>
        </section>
      )}
    </div>
  );
}
