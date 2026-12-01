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
| Applicants (on the job page) | recruiter | `GET /applications?jobId=`, `POST /applications/{id}/advance\|hire\|reject` (assumed, see below) |
| Find candidates | recruiter | `GET /candidates?name=&skill=&minExperience=` |
| Job board, job page + Apply | anyone / candidate | `GET /jobs`, `GET /jobs/{id}`, `POST /applications` (assumed) |
| My applications | candidate | `GET /applications`, `POST /applications/{id}/withdraw` (assumed) |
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

## Assumed applications contract

The backend does not have applications yet. `src/api/applications.ts` and the `Application` type in
`src/api/types.ts` assume the following. Until it exists those screens show `404 NOT_FOUND "Route not found"`.
When the real endpoints land, change those two files and set `APPLICATIONS_CONTRACT_IS_ASSUMED` to `false`
to hide the notice.

| Method | Path | Body | Who |
|---|---|---|---|
| POST | `/applications` | `{ jobId, coverLetter? }` | candidate |
| GET | `/applications?jobId=&status=&limit=&offset=` | | candidate: own; recruiter: applications to their jobs |
| GET | `/applications/{id}` | | |
| POST | `/applications/{id}/advance` | | recruiter; moves to the next hiring stage |
| POST | `/applications/{id}/hire` | | recruiter |
| POST | `/applications/{id}/reject` | `{ reason? }` | recruiter |
| POST | `/applications/{id}/withdraw` | | candidate |

Response: `{ id, jobId, candidateId, status: active|hired|rejected|withdrawn, currentStage: { position, name,
isInterviewStage } | null, coverLetter?, stageHistory?, decidedAt?, createdAt, updatedAt }`, and the usual
`Page` wrapper (`items, total, limit, offset`) for the list.
