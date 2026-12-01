# Product Requirements Document (PRD) — AI Journey Maker

**Version:** 1.0  
**Status:** Approved for Implementation  
**Positioning:** *"From Knowledge Transfer to Testing-Ready Journeys."*

---

## 1. Problem Statement

Software QA and testing teams lose substantial engineering time repeatedly scheduling Knowledge Transfer (KT) sessions with Business Analysts (BAs) and Subject Matter Experts (SMEs). Existing KT artifacts suffer from four systemic failures:

1. **Fragmented Context:** Meeting recordings sit in one drive, chat transcripts in another, and ad-hoc screenshots in Word documents or Confluence pages.
2. **Stale & Unverified Documentation:** Written SOPs quickly diverge from actual application behavior across Development, QA, Staging, and Production environments.
3. **Conflation of Observation and Expectation:** Testers cannot distinguish whether a screen behavior shown during a demo was *actually observed* (`observed_result`) versus what the business *expects* the system to do (`expected_result`), or whether hidden business rules govern branching.
4. **Zero Traceability:** Manual test cases rarely link back to exact transcript quotes, UI events, or timestamped screenshots.

## 2. Product Vision

AI Journey Maker transforms live application demonstrations, KT meetings, screen recordings, transcripts, and real application interactions into **structured, evidence-backed, versioned, and testing-ready application journeys**. Every workflow step is traceable to normalized UI events, OCR-indexed screenshots, and timestamped transcript segments—and goes through formal BA/QA Lead review before being published to testers as an interactive journey and downloadable PDF.

## 3. Target Users & Personas

| Role | Primary Goals | Key Pain Points Solved |
|---|---|---|
| **Organization Owner** | Provision workspace, control security/retention, monitor usage | Data governance, cross-project visibility |
| **Organization Administrator** | Manage teams, projects, environments, RBAC | Onboarding testers safely across environments |
| **Business Analyst (BA)** | Capture KT demos once, document business rules & expected results | Eliminates repetitive KT calls |
| **Scrum Master** | Track KT completion and documentation readiness per sprint | Visibility into blocked/missing workflow specs |
| **QA Lead** | Review AI-extracted drafts, resolve contradictions, approve versions | Ensures test coverage & evidence quality before sign-off |
| **QA Tester** | Follow step-by-step interactive journeys, inspect screenshots, export PDF | Self-serve testing without chasing SMEs |
| **Reviewer** | Verify domain accuracy, annotate gaps/unknowns | Structured review queue with evidence side-by-side |
| **Read-only Viewer** | Inspect approved journeys and audit history | Safe stakeholder access |

## 4. Product Goals & Non-Goals

### Goals
- Capture synchronized multimodal evidence across **Web (Chrome MV3 extension)**, **Desktop (Tauri agent)**, **Mobile (React Native client)**, and **Meetings (upload + provider-neutral live adapter)**.
- Normalize all capture signals into one **Shared Capture Protocol**.
- Run an **evidence-first AI pipeline** that separates `observed_result` from `expected_result`, flags `unknown` gaps and contradictions, and binds every claim to verified session evidence IDs.
- Provide a **React Flow Journey Builder** for human-in-the-loop editing, branching, and review.
- Publish **immutable approved workflow versions** for QA execution and **Playwright-rendered PDF exports**.

### Non-Goals
- Acting as a generic chatbot or freeform meeting summarizer.
- Bypassing OS security boundaries (no covert keylogging, no hidden background browsing capture, no private password/cookie harvesting).
- Auto-publishing AI-generated workflows without human review/approval.
- Replacing test execution runners (though journeys are testing-ready and exportable).

## 5. Functional Requirements

- **FR-01 Multi-Tenant Auth & RBAC:** Registration, login, refresh token rotation, session revocation, password reset, org creation, invitations, 8-role backend-enforced RBAC, PostgreSQL RLS.
- **FR-02 Project & Environment Management:** Projects scoped to organizations; environments (`Development`, `QA`, `Staging`, `Production`) with base URLs and metadata.
- **FR-03 Capture Session & Source Management:** Create sessions, register web/desktop/mobile/meeting sources, record explicit user consent/recording notice, monitor capture health.
- **FR-04 Shared Event Ingestion:** Idempotent batched event ingestion conforming to Capture Protocol JSON Schema v1.0, sequence ordering, bounded payload validation.
- **FR-05 Media & Transcript Uploads:** Short-lived pre-signed URLs for large video/audio (`MP4`, `WebM`, `MOV`, `MP3`, `WAV`, `M4A`) and transcripts (`TXT`, `VTT`, `SRT`, `JSON`), SHA-256 checksum & MIME verification.
- **FR-06 Multimodal Processing Pipeline:** Resumable Celery stages (upload validation, audio extraction, transcription, keyframe extraction, deduplication, OCR, visual UI analysis, event normalization, timeline sync, AI extraction, evidence validation, gap/contradiction detection).
- **FR-07 Journey Builder (React Flow):** Visual graph (`start`, `action`, `decision`, `system_result`, `end`, `unknown`), branching edges (`next`, `conditional`, `alternative`, `exception`, `failure`), step/rule/evidence editors, undo/redo, autosave.
- **FR-08 Review & Approval Lifecycle:** Draft -> In Review -> Changes Requested / Rejected -> Approved (immutable version snapshot). Editing an approved version forks a new draft.
- **FR-09 Interactive QA Journey Viewer & Search:** Guided step-by-step execution view, branch navigation, screenshot & evidence drawer, issue reporting, PostgreSQL full-text search.
- **FR-10 PDF Export:** Asynchronous Playwright HTML-to-PDF export with TOC, workflow diagram, screenshots, actions, observed/expected results, rules, evidence refs, and approval signature block.

## 6. Non-Functional Requirements

- **Security:** Argon2id password hashing, tenant isolation at API + PostgreSQL RLS, prompt injection isolation, private object storage with short-lived signed URLs, zero client-exposed AI keys.
- **Reliability:** Idempotent ingestion & Celery tasks with exponential backoff, persisted intermediate stage outputs (e.g., OCR failure never forces re-transcription).
- **Performance:** Paginated APIs, batched event ingestion, asynchronous media & PDF pipelines.
- **Accessibility & UX:** WCAG 2.1 AA target, keyboard navigation, light/dark themes, responsive enterprise layout.

## 7. User Stories & Acceptance Criteria (Core Highlights)

- *US-01:* As a BA, I can start a capture session for Project X (QA env), record a web flow via the Chrome extension while uploading a KT video, so both sources align on one timeline.
  - *AC:* Browser events and uploaded recording share `session_id`; sync engine computes `clock_offset` and binds evidence windows.
- *US-02:* As a QA Lead, I can review an AI-generated workflow, inspect missing evidence or contradictions, edit steps in React Flow, and approve an immutable version.
  - *AC:* Approving locks `workflow_versions.is_immutable = true`; subsequent edits create `version_number + 1` in `draft`.
- *US-03:* As a QA Tester, I can open an approved journey, step through branches, view observed vs expected results and screenshots, and export a formatted PDF.
  - *AC:* PDF contains all 21 required sections, embedded screenshots, and valid pagination.

## 8. Business Rules & Platform Limitations

- **BR-01:** `expected_result` must remain `null` unless explicit specification/transcript/reviewer evidence supports it; never copy `observed_result` automatically.
- **BR-02:** AI-generated evidence references must resolve to records belonging to the exact `session_id` and `organization_id`.
- **Platform Limitations:**
  - Chrome MV3 service workers suspend when idle; extension persists queue/state in `chrome.storage.local` and `IndexedDB`.
  - Chrome extension strips password inputs, auth tokens, cookies, card numbers, and excluded domains client-side.
  - Desktop UI Automation/Accessibility trees vary across Windows UIA, macOS ScreenCaptureKit+AX, and Linux PipeWire+AT-SPI; unsupported capabilities are explicitly reported in the platform capability matrix.
  - iOS sandboxing prevents third-party cross-app DOM/UI inspection; iOS supports ReplayKit recording & screenshot import only.

## 9. MVP Scope, Success Metrics & Risks

- **MVP Scope:** Full SaaS auth/RBAC/orgs/projects, Capture Protocol, Chrome MV3 extension, media/transcript upload, Celery pipeline (local/provider AI), timeline sync, React Flow Journey Builder, review/approval, QA Viewer, FTS search, Playwright PDF export, Desktop/Mobile client architectures + adapters.
- **Success Metrics:** Workflow step precision/recall, evidence coverage %, unsupported claim rate (<5%), human correction time reduction, export completion reliability.
- **Risks:** Clock drift across devices (mitigated via multi-anchor sync), LLM hallucinated IDs (mitigated via backend ID resolution & strict Pydantic schema validation), large media timeouts (mitigated via pre-signed direct uploads & chunked Celery processing).
