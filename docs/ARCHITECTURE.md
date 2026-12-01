# Architecture Overview — AI Journey Maker

## 1. Architectural Style: Modular Monolith + Distributed Workers

AI Journey Maker is built as a **Modular Monolith** (`services/api`) paired with specialized **Celery background workers** (`services/worker`) and a **Next.js App Router frontend** (`apps/web`). This maximizes velocity for a small engineering team while enforcing clean domain module boundaries (`app/modules/*`) so high-load stages (e.g., video transcription or OCR) scale horizontally via dedicated Celery queues without microservice network overhead.

```mermaid
flowchart LR
    subgraph Clients
        Web[Next.js Web App]
        Ext[Chrome MV3 Extension]
        Desk[Tauri Desktop Agent]
        Mob[React Native Mobile]
    end

    subgraph Edge["API & Storage Edge"]
        API[FastAPI Modular Monolith /api/v1]
        S3[(S3 / MinIO Private Storage)]
    end

    subgraph Data["State & Broker"]
        PG[(PostgreSQL 16 + RLS + FTS)]
        Redis[(Redis 7 Broker & Cache)]
    end

    subgraph Workers["Celery Worker Queues"]
        W1[ingestion / media]
        W2[transcription / vision]
        W3[synchronization / ai_workflow]
        W4[exports - Playwright PDF]
    end

    Web -->|REST + Cookies/JWT| API
    Ext -->|Capture Protocol Events| API
    Desk -->|Capture Protocol Events| API
    Mob -->|Capture Protocol Events| API
    Clients -->|Pre-signed PUT| S3

    API --> PG
    API --> Redis
    API --> S3

    Redis --> Workers
    Workers --> PG
    Workers --> S3
    W3 -->|Provider Interface| AI[OpenAI / Gemini / Anthropic / Local Dev]
```

## 2. Core Architectural Pillars

1. **Shared Capture Protocol (`packages/capture-protocol`):** Web, Desktop, Mobile, and Meeting adapters emit identical normalized JSON envelopes (`event_id`, `session_id`, `source_id`, `platform`, `event_type`, `sequence_number`, `occurred_at`, `relative_time_ms`, `element`, `action`, `redaction`, `payload`).
2. **Evidence-First AI Pipeline:** Multimodal artifacts are synchronized onto one session timeline before AI extraction. The AI layer cannot invent database IDs or expected results—backend validation maps references to real `transcript_segments`, `screenshots`, and `capture_events`.
3. **Immutable Versioning:** Published workflows are frozen snapshots. QA testers always view a deterministic approved version, while BAs iterate safely on a new draft version.
4. **Defense-in-Depth Tenant Isolation:** Membership checks at FastAPI dependency injection + scoped repository queries + PostgreSQL Row-Level Security (`SET LOCAL app.current_org_id`).

## 3. Repository & Module Map

- `apps/web`: Next.js 15 App Router, TypeScript strict, Tailwind CSS, shadcn/ui components, React Flow editor, TanStack Query, React Hook Form + Zod.
- `apps/browser-extension`: Chrome Manifest V3 TypeScript extension with persistent MV3 storage queue, DOM accessible-name extraction, and strict privacy redaction.
- `apps/desktop-agent`: Tauri + Rust + TypeScript client with explicit OS capability matrix (Windows UIA, macOS ScreenCaptureKit, Linux PipeWire/AT-SPI).
- `apps/mobile`: React Native client targeting Android `MediaProjection` + iOS `ReplayKit`/import architecture.
- `services/api`: FastAPI, SQLAlchemy 2.x, Alembic, Argon2id, PyJWT, Pydantic v2, OpenTelemetry.
- `services/worker`: Celery workers & pipeline stages (`ingestion`, `media`, `transcription`, `vision`, `synchronization`, `ai_workflow`, `exports`).
- `packages/*`: Shared schemas (`capture-protocol`, `workflow-schema`, `shared-types`) consumed across backend and clients.
