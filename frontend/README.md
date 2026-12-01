# SmartHire test frontend

A plain React + Vite + TypeScript UI for checking backend changes by hand. It is not a product UI:
there is no client-side validation, so whatever you type is sent to the backend and its error envelope is shown
as-is (HTTP status, `code`, `message`, per-field `details` next to each input, and `requestId`).

## Run

```bash
docker compose up -d          # backend on http://localhost:8000
cd frontend
npm install
npm run dev                   # http://localhost:5173
```

The dev server proxies `/api/*` to the backend, stripping the `/api` prefix, so the backend needs no CORS setup.
To point it at a backend on another port, set `BACKEND_URL`: `BACKEND_URL=http://localhost:9000 npm run dev`.

`npm run typecheck` / `npm run build` check the code.

## Screens

| Screen | Role | Backend calls |
|---|---|---|
| Sign in / Register | anyone | `POST /auth/token` (form-encoded), `GET /auth/me`, `POST /recruiters`, `POST /candidates` |
| My jobs, Post a job, job page | recruiter | `GET/POST/PATCH/DELETE /jobs`, `PUT /jobs/{id}/hiring-stages`, `POST /jobs/{id}/publish\|close\|reopen` |
| Applicants (on the job page) | recruiter | `GET /applications?jobId=`, `POST /applications/{id}/advance\|hire\|reject` |
| Find candidates | recruiter | `GET /candidates?name=&skill=&minExperience=` |
| Job board, job page + Apply | anyone / candidate | `GET /jobs`, `GET /jobs/{id}`, `POST /applications` |
| My applications | candidate | `GET /applications`, `POST /applications/{id}/withdraw` |
| Profile | signed in | `GET/PATCH/DELETE /recruiters/{id}` or `/candidates/{id}` |
| Email outbox | anyone | none; lists the simulated emails |
| API console | anyone | raw requests with presets (malformed JSON, non-UUID id, unknown filter, duplicate stages, …) |

Every status action stays clickable even when the backend should reject it, so illegal transitions
(e.g. reopening a draft → `409 CONFLICT_STATE`) can be checked from the UI. Buttons expected to succeed are
highlighted.

A `401` on a request that carried a token signs the user out and shows the backend's reason as a toast.

## Simulated emails

There is no email service. When an action that would send an email succeeds, the frontend builds the message
(`src/notifications/emailTemplates.ts`), shows a toast, logs the full message to the browser console
(collapsed group prefixed `[email]`), and adds it to the **Email outbox** page (resets on reload).

| Trigger | Recipient |
|---|---|
| Registration | the new account |
| Job published / closed | the recruiter |
| Application submitted | the candidate and the job's recruiter |
| Application advanced, hired or rejected | the candidate |
| Application withdrawn | the job's recruiter |

## Applications contract

The backend implements the applications endpoints (`APPLICATIONS_CONTRACT_IS_ASSUMED` is `false`, so the notice is
hidden).

| Method | Path | Body | Who |
|---|---|---|---|
| POST | `/applications` | `{ jobId, coverLetter? }`, optional `Idempotency-Key` header | candidate |
| GET | `/applications?jobId=&status=&limit=&offset=` | | candidate: own; recruiter: applications to their jobs |
| GET | `/applications/{id}` | | the candidate or the job's recruiter |
| POST | `/applications/{id}/advance` | | recruiter; moves to the next hiring stage |
| POST | `/applications/{id}/hire` | | recruiter |
| POST | `/applications/{id}/reject` | `{ reason? }` | recruiter |
| POST | `/applications/{id}/withdraw` | | candidate |

Response: `{ id, jobId, candidateId, status: active|hired|rejected|withdrawn, currentStage: { position, name,
isInterviewStage }, coverLetter, rejectionReason, stageHistory: [{ fromStage, toStage, status, reason, changedAt }],
decidedAt, createdAt, updatedAt }`, and the usual `Page` wrapper (`items, total, limit, offset`) for the list.

The Apply form sends an `Idempotency-Key` by default (toggle it off, or click **New key** for a fresh one).
Applying again with the same key and cover letter shows a "replayed" notice instead of a duplicate error.

Rules worth checking from the UI: a second application to the same job → `409 DUPLICATE_APPLICATION`; too little
experience → `422 NOT_ELIGIBLE`; job or candidate limit reached → `409 APPLICATION_LIMIT_REACHED`; advancing past the
last stage or acting on a decided application → `409 CONFLICT_STATE`.

## Job publishing

`POST /jobs/{id}/publish` returns `202` with the job in `processing`. The backend's publishing pipeline then moves it
to `published` (or `failed`, with `publicationError`). The job page polls every second while the job is
`processing`, then shows the result and the extracted skills, keywords and description sections; the simulated
"job published" email is sent when polling sees `published`. If the pipeline is unreachable the call returns
`503 SERVICE_UNAVAILABLE` and the job is left `failed`, so it can be published again.
