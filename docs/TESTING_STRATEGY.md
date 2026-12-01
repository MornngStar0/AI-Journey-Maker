# Testing Strategy — AI Journey Maker

## 1. Test Layers

1. **Backend Unit & Integration (`services/api/tests/`, `pytest`):**
   - Auth lifecycle (register, login, Argon2id verification, refresh token rotation, reuse revocation, rate limiting, password reset).
   - RBAC & Multi-Tenant Isolation (cross-org read/write denial, role escalation prevention).
   - Project, Environment, Capture Session, Source, Pre-signed Upload validation, Event Batch idempotency.
   - Workflow versioning immutability, Review approval/rejection transitions, PDF export generation.
   - Security suite (path traversal, SQLi/XSS payloads, prompt injection resilience in AI pipeline).
2. **AI Pipeline & Evaluation (`tests/ai_eval/`):**
   - Annotated golden KT session dataset measuring step precision, step recall, sequence ordering accuracy, branch accuracy, evidence coverage, evidence alignment error, unsupported claim rate, and duplicate step rate.
   - Deterministic `local_dev` tests run in CI; live LLM smoke tests run optionally when provider API keys are present.
3. **Browser Extension (`apps/browser-extension/tests/`, Vitest):**
   - Capture Protocol normalization, sensitive field redaction (passwords, cards, tokens), excluded domain checks, persistent storage queue & offline retry.
4. **Frontend Unit & Component (`apps/web/tests/`, Vitest + React Testing Library):**
   - Form validation (Zod), auth guards, dashboard/capture/viewer components.
5. **End-to-End (`tests/e2e/`, Playwright):**
   - Full primary user journey: Register -> Create Org -> Create Project & Env -> Create Capture Session -> Upload Recording/Transcript & Ingest Browser Events -> Process Pipeline -> Inspect & Edit Workflow -> Approve Version -> Open QA Tester View -> Export PDF.
