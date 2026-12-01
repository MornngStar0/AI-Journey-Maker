# Product Roadmap — AI Journey Maker

- **Phase 1 (Current Release — v1.0 Foundation & Core Platform):**
  - Multi-tenant SaaS auth, RBAC, PostgreSQL RLS, Organizations, Projects & Environments.
  - Shared Capture Protocol v1.0, Pre-signed S3/Local uploads, Chrome MV3 extension.
  - Multimodal Celery pipeline (Audio, Whisper/Dev STT, Keyframes, OCR, Visual Analysis, Multi-Anchor Timeline Sync, Evidence-First AI Extraction, Validation).
  - React Flow Journey Builder, Immutable Workflow Versioning, Review Queue, QA Interactive Viewer, FTS Search, Playwright PDF Export.
  - Desktop Agent (Tauri + Platform Adapter Matrix) & Mobile Client (React Native Android MediaProjection + iOS ReplayKit architecture).
- **Phase 2 (Near-Term Enhancements):**
  - Native Zoom Marketplace App & Microsoft Teams Bot OAuth production onboarding.
  - Jira / Azure DevOps / Linear issue creation directly from QA Viewer "Report Issue".
  - Optional `pgvector` semantic similarity cross-session workflow comparison & diffing UI.
- **Phase 3 (Enterprise Scale):**
  - SAML 2.0 / OIDC SSO, SCIM provisioning, customer-managed KMS keys, and automated Playwright test script export from approved journeys.
