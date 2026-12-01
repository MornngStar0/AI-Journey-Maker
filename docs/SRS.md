# Software Requirements Specification (SRS) — AI Journey Maker

**Version:** 1.0  
**Audience:** Engineering, Security, QA, DevOps

---

## 1. System Overview & Functional Specifications

AI Journey Maker is a multi-tenant cloud SaaS implemented as a **Modular Monolith** (FastAPI API + Celery workers + Next.js web app + multi-platform capture clients) backed by PostgreSQL 16, Redis 7, and S3-compatible object storage.

### Functional Modules
1. **Identity & Access (`auth`, `users`, `organizations`, `memberships`, `invitations`):**
   - Password hashing via Argon2id (`argon2-cffi`).
   - Short-lived JWT access tokens (15 min) + opaque rotating refresh tokens stored hashed in DB (`user_sessions`) with revocation family tracking.
   - Rate limiting on `/auth/login`, `/auth/register`, `/auth/forgot-password` (sliding window via Redis / in-memory fallback).
2. **Project Topology (`projects`, `application_environments`):**
   - Org-scoped projects with unique slug per org; environments (`development`, `qa`, `staging`, `production`) with optional base URLs.
3. **Capture & Ingestion (`capture_sessions`, `capture_sources`, `uploads`, `ingestion`):**
   - Session state machine: `draft` -> `active` -> `completing` -> `processing` -> `completed` | `failed`.
   - Batch event endpoint `POST /api/v1/sessions/{id}/events/batch` enforces Capture Protocol v1.0 JSON Schema, max batch size (500 events / 2 MB), and idempotency via `(session_id, source_id, event_id)` unique constraint.
   - Pre-signed upload workflow (`POST /uploads/initiate`, `POST /uploads/{id}/complete`) enforcing allowed MIME types, max file size (configurable, default 2 GB), SHA-256 checksum, and sanitized object keys (preventing `../` path traversal).
4. **Multimodal Processing (`media_processing`, `transcription`, `screenshots`, `ocr`, `visual_analysis`, `synchronization`, `ai_workflow_generation`, `workflow_validation`):**
   - Each stage writes durable artifacts and transitions a `processing_jobs` stage ledger so partial retries resume from the failed stage.
5. **Journey Authoring & Governance (`workflows`, `workflow_versions`, `journey_builder`, `evidence`, `reviews`, `approvals`, `exports`):**
   - Versioned DAG/graph stored in `workflow_versions`, `workflow_steps`, `workflow_edges`, and `evidence_links`.
   - Immutability guard: `PATCH /versions/{id}` rejects mutations if `status == 'approved'` or `is_immutable == True` (`409 Conflict`).

## 2. API Requirements

- Base URL: `/api/v1`
- OpenAPI 3.1 schema served at `/openapi.json` and `/docs` (Swagger UI).
- Content-Type: `application/json; charset=utf-8` (except binary download `/exports/{id}/download` and multipart/signed upload PUT).
- Standard Error Envelope:
  ```json
  {
    "error": {
      "code": "VALIDATION_ERROR",
      "message": "Human-readable summary",
      "request_id": "req_...",
      "details": []
    }
  }
  ```
- Pagination: `page` (default 1), `page_size` (default 20, max 100), returning `items`, `total`, `page`, `page_size`.
- Idempotency: `Idempotency-Key` header supported on ingestion, workflow creation, and export triggers.

## 3. Data, Security & Privacy Requirements

- **UUIDv4** primary keys for all entities.
- **UTC** timestamps (`TIMESTAMPTZ`) everywhere.
- **Tenant Isolation:** Every API endpoint extracts authenticated `user_id` and validates membership in target `organization_id`. Database sessions set `SET LOCAL app.current_org_id = '<org_uuid>'` inside transactions where PostgreSQL RLS policies enforce `organization_id = current_setting('app.current_org_id', true)::uuid`.
- **AI Untrusted Input Boundary:** Transcripts, OCR text, and DOM labels are delimited inside structured untrusted-data blocks; LLM outputs are parsed strictly through Pydantic models and verified against valid session evidence IDs before persistence.
- **Security Headers:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Strict-Transport-Security` (when HTTPS enabled), strict CORS origin allowlist.

## 4. Processing, Performance & Reliability Requirements

- **Queues:** `ingestion`, `transcription`, `media`, `vision`, `synchronization`, `ai_workflow`, `exports`.
- **Retries:** Bounded (`max_retries=3`), exponential backoff with jitter (`countdown = 2 ** retry * 15`), dead-letter status marking (`failed` with structured `error_detail`).
- **Timeouts:** Hard & soft Celery task time limits per queue; HTTP AI provider timeout (default 60s) with provider-error normalization.
- **Health Checks:** `/health/live` (process liveness) and `/health/ready` (DB, Redis, Storage connectivity).

## 5. Compatibility, Accessibility & Recovery

- **Web UI:** Chrome, Edge, Firefox, Safari (latest 2 versions); responsive desktop (1280px+), tablet (768px+), mobile (375px+).
- **Extension:** Chromium Manifest V3 (Chrome 116+).
- **Accessibility:** Semantic HTML, ARIA labels on interactive graph controls, keyboard navigation in Journey Viewer and forms, focus rings, sufficient contrast in light and dark modes.
- **Backup & Recovery:** Daily logical backups (`pg_dump` custom format) + WAL archiving recommendation; S3 bucket versioning and lifecycle expiration aligned with `retention_policies`.
