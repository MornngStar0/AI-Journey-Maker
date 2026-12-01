# AI Journey Maker

> **"From Knowledge Transfer to Testing-Ready Journeys."**

AI Journey Maker is a production-grade, multi-tenant B2B SaaS platform that transforms application demonstrations, Knowledge Transfer (KT) meetings, screen recordings, transcripts, and live application interactions into **structured, evidence-backed, versioned, and testing-ready application workflows**.

## Key Capabilities

- **Multi-Platform Capture Protocol (`packages/capture-protocol`):** Shared normalized event schema across **Chrome MV3 Browser Extension**, **Tauri Desktop Agent**, **React Native Mobile Client**, and **Meeting Capture** (upload + provider-neutral live adapter).
- **Evidence-First Multimodal AI Pipeline (`services/worker`):** Audio extraction, transcription, keyframe deduplication, OCR, visual UI analysis, multi-anchor timeline synchronization, and validated workflow extraction separating `observed_result` from `expected_result`.
- **Interactive Journey Builder & QA Viewer (`apps/web`):** Next.js App Router + TypeScript + Tailwind + shadcn/ui + React Flow editor with branching, evidence side-panel, review/approval workflow, immutable versioning, full-text search, and Playwright PDF exports.
- **Enterprise Security & Governance (`services/api`):** FastAPI Modular Monolith with Argon2id hashing, rotating refresh tokens, 8-role backend RBAC, PostgreSQL Row-Level Security (RLS), private S3 signed URLs, retention policies, and audit logs.

## Monorepo Layout

```text
apps/
  web/                 Next.js 15 + TypeScript + React Flow SaaS frontend
  browser-extension/   Chrome Manifest V3 capture extension
  desktop-agent/       Tauri + Rust native desktop capture architecture & adapters
  mobile/              React Native Android/iOS capture client
services/
  api/                 FastAPI modular monolith + SQLAlchemy 2.x + Alembic
  worker/              Celery distributed multimodal & PDF export workers
packages/
  capture-protocol/    Shared event JSON Schema, TS types & Python validators
  workflow-schema/     Shared Workflow v1.0 JSON Schema & graph validator
  shared-types/        Shared TypeScript domain types
infrastructure/        Dockerfiles, migrations, deployment, monitoring & scripts
docs/                  Full PRD, SRS, Architecture, Security, Ops & ADR docs
tests/                 Playwright E2E tests & AI evaluation dataset/runner
```

## Quick Start

See [docs/ENVIRONMENT_SETUP.md](docs/ENVIRONMENT_SETUP.md) for local and Docker setup instructions.

```bash
cp .env.example .env
docker compose up --build
```
