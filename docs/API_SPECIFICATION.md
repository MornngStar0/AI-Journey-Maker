# API Specification — AI Journey Maker (`/api/v1`)

**Base Path:** `/api/v1`  
**Interactive Docs:** `/docs` (Swagger UI), `/redoc`, `/openapi.json`  
**Authentication:** `Authorization: Bearer <access_token>` and/or HttpOnly `ajm_access_token` cookie; `X-Organization-Id: <uuid>` header for org-scoped endpoints (or path `/organizations/{id}`).

## 1. Endpoint Catalog

### Authentication (`/auth`)
- `POST /api/v1/auth/register` — Create user + optional initial organization (`201`). Rate limited.
- `POST /api/v1/auth/login` — Verify Argon2id password, issue access + rotating refresh token (`200`). Rate limited + brute-force lockout.
- `POST /api/v1/auth/logout` — Revoke current refresh token family & clear cookies (`200`).
- `POST /api/v1/auth/refresh` — Rotate refresh token; revoke entire family on reuse detection (`200`).
- `POST /api/v1/auth/forgot-password` — Generate expiring reset token (logged/dispatched via notification adapter) (`202`).
- `POST /api/v1/auth/reset-password` — Validate reset token, update Argon2id password hash, revoke sessions (`200`).
- `GET /api/v1/auth/me` — Return current user profile & organization memberships (`200`).

### Organizations & Members (`/organizations`)
- `GET /api/v1/organizations` — List organizations the authenticated user belongs to.
- `POST /api/v1/organizations` — Create a new organization (creator becomes `owner`).
- `GET /api/v1/organizations/{id}` — Retrieve organization details & settings.
- `PATCH /api/v1/organizations/{id}` — Update organization name, settings, or retention/security policy (`owner`, `admin`).
- `GET /api/v1/organizations/{id}/members` — List members and roles.
- `POST /api/v1/organizations/{id}/invitations` — Invite member by email & role (`owner`, `admin`).
- `POST /api/v1/invitations/accept` — Accept an invitation token for the authenticated user.
- `PATCH /api/v1/organizations/{id}/members/{member_id}` — Update member role or status (`owner`, `admin`).

### Projects & Environments (`/projects`, `/environments`)
- `POST /api/v1/projects` — Create project (`owner`, `admin`, `ba`, `qa_lead`).
- `GET /api/v1/projects` — Paginated search/filter (`q`, `status`).
- `GET /api/v1/projects/{id}` — Project details + environment summary.
- `PATCH /api/v1/projects/{id}` — Update/archive project.
- `DELETE /api/v1/projects/{id}` — Soft-archive or delete project (`owner`, `admin`).
- `POST /api/v1/projects/{id}/environments` — Add environment (`development`, `qa`, `staging`, `production`).
- `GET /api/v1/projects/{id}/environments` — List project environments.
- `PATCH /api/v1/environments/{id}` — Update environment base URL or metadata.

### Capture Sessions, Sources, Events & Uploads
- `POST /api/v1/sessions` — Create capture session with consent metadata.
- `GET /api/v1/sessions` — List sessions filtered by `project_id`, `status`.
- `GET /api/v1/sessions/{id}` — Session detail including sources, media assets, event counts, and latest job.
- `PATCH /api/v1/sessions/{id}` — Update session status (`active`, `completing`, `completed`) or title.
- `POST /api/v1/sessions/{id}/sources` — Register capture source (`web`, `desktop`, `android`, `ios`, `meeting`) + capability matrix.
- `POST /api/v1/sessions/{id}/events/batch` — Ingest up to 500 Capture Protocol v1.0 events idempotently.
- `POST /api/v1/sessions/{id}/screenshots` — Register/upload screenshot metadata or image payload.
- `POST /api/v1/uploads/initiate` — Validate MIME & size, return short-lived pre-signed upload target + `asset_id`.
- `POST /api/v1/uploads/{id}/complete` — Verify uploaded object & SHA-256 checksum, transition to `ready`.
- `GET /api/v1/uploads/{id}` — Upload asset status & short-lived signed download URL.

### Meetings & Processing
- `POST /api/v1/meetings/live` — Start live meeting capture session via provider adapter (`dev_mock`, `browser_media`, `zoom`, `teams`).
- `POST /api/v1/meetings/{id}/stop` — Stop live meeting capture and finalize stream.
- `POST /api/v1/meetings/upload` — Register uploaded recording or transcript (`TXT`, `VTT`, `SRT`, `JSON`) for a session.
- `POST /api/v1/sessions/{id}/process` — Trigger multimodal Celery processing pipeline (`202`).
- `GET /api/v1/jobs/{id}` — Processing job stage ledger & timestamps.
- `POST /api/v1/jobs/{id}/retry` — Retry failed processing job from failed stage.
- `POST /api/v1/jobs/{id}/cancel` — Cancel active processing job.

### Workflows, Versions, Evidence, Reviews & Exports
- `POST /api/v1/workflows`, `GET /api/v1/workflows`, `GET /api/v1/workflows/{id}`
- `POST /api/v1/workflows/{id}/versions` — Create new draft version (or fork from approved version).
- `GET /api/v1/versions/{id}`, `PATCH /api/v1/versions/{id}`
- `PATCH /api/v1/versions/{id}/steps/{step_id}` — Edit step fields, positions, business rules, expected_result.
- `POST /api/v1/versions/{id}/edges` — Add/update workflow edge.
- `GET /api/v1/steps/{id}/evidence`, `POST /api/v1/steps/{id}/evidence`
- `POST /api/v1/versions/{id}/submit-review`, `POST /api/v1/versions/{id}/approve`, `POST /api/v1/versions/{id}/request-changes`, `POST /api/v1/versions/{id}/reject`
- `POST /api/v1/versions/{id}/exports`, `GET /api/v1/exports/{id}`, `GET /api/v1/exports/{id}/download`
- `GET /api/v1/search` — Full-text search across workflows, steps, business rules, and transcripts.
- `GET /api/v1/audit-logs` — Tenant-scoped audit log listing.
