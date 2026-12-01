# System Design — AI Journey Maker

## 1. End-to-End Capture to Testing Flow

```mermaid
sequenceDiagram
    participant BA as Business Analyst
    participant Ext as Chrome Extension
    participant API as FastAPI Backend
    participant S3 as Object Storage
    participant W as Celery Pipeline
    participant QA as QA Lead / Tester

    BA->>API: POST /sessions (project, env, consent)
    BA->>Ext: Start Capture (paired to session)
    Ext->>API: POST /sessions/{id}/events/batch (normalized events)
    BA->>API: POST /uploads/initiate (KT recording.mp4)
    API-->>BA: Pre-signed PUT URL
    BA->>S3: Upload recording binary directly
    BA->>API: POST /uploads/{id}/complete
    BA->>API: POST /sessions/{id}/process
    API->>W: Enqueue pipeline DAG
    W->>W: Validate -> Audio -> Transcribe -> Keyframes -> Dedup -> OCR -> Visual -> Sync -> AI Extract -> Validate Evidence
    W->>API: Persist Draft WorkflowVersion + Steps + Edges + EvidenceLinks
    QA->>API: Open Review Queue & Journey Builder
    QA->>API: PATCH steps / POST approve
    API->>API: Freeze immutable WorkflowVersion
    QA->>API: POST /versions/{id}/exports (PDF)
    W->>S3: Render Playwright HTML->PDF & store
    QA->>API: GET /exports/{id}/download
```

## 2. Backend Module Boundaries

Each module inside `services/api/app/modules/<domain>/` follows a consistent structure:
- `router.py` — FastAPI route definitions, RBAC dependencies, request/response schemas.
- `service.py` — Business rules, orchestration, audit logging, transaction boundaries.
- `repository.py` — Tenant-scoped SQLAlchemy 2.x queries.
- `schemas.py` — Pydantic v2 DTOs.

Modules communicate via well-defined Python service interfaces and Celery task signatures rather than reaching directly into another module's internal ORM helpers without tenant checks.

## 3. State Persistence & Fault Tolerance

- **Intermediate Stage Persistence:** Each `processing_jobs` record stores a `stage_states` JSONB ledger (`status`, `started_at`, `completed_at`, `error`, `artifact_summary`, `attempt`). Re-running a failed job inspects completed stages and skips already-persisted outputs (e.g., existing `transcript_segments` or `screenshots`).
- **Idempotency:**
  - `capture_events` deduplicates on `(session_id, source_id, event_id)`.
  - Upload completion verifies object existence and SHA-256 hash before marking `ready`.
  - Worker tasks check current stage status before mutating records to avoid duplicate steps on Celery redelivery.

## 4. Storage Key Naming Convention

Object storage keys never expose raw user filenames directly in URLs and prevent path traversal:
`orgs/{organization_id}/projects/{project_id}/sessions/{session_id}/{asset_type}/{asset_id}/{sanitized_basename}`

Downloads are served via short-lived pre-signed URLs (default 300 seconds) or authenticated streaming proxy with RBAC verification.
