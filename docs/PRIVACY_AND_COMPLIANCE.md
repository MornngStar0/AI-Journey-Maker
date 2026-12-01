# Privacy & Compliance — AI Journey Maker

## 1. Technical Privacy Controls

- **Explicit Recording Notice & Consent:** Capture sessions require `consent_confirmed = true` and track `recording_notice_shown = true` before capture begins.
- **Data Minimization:** Browser extension strips passwords, tokens, cookies, and payment card fields client-side before transmission.
- **Retention Policies (`retention_policies`):** Each organization configures `media_retention_days` (e.g., 90 days), `derived_retention_days` (e.g., 365 days), and `audit_retention_days`.
- **Purge & Deletion Workflows:** Deleting a capture session or triggering retention purge removes object storage binaries, derived screenshots/transcripts, and records audit entries.

## 2. Regulatory Considerations (Including India DPDP Act 2023 & GDPR)

> **Disclaimer:** Technical controls support compliance programs but do not constitute legal certification or legal compliance by themselves. Organizations must obtain independent legal review.

- **Digital Personal Data Protection Act (India, DPDP 2023):**
  - *Notice & Consent (Sec. 5–6):* Explicit capture notice & consent flag recorded at session creation.
  - *Purpose Limitation & Minimization:* Capture scoped strictly to authorized application sessions and excluded domains.
  - *Data Principal Rights (Correction & Erasure, Sec. 12):* Organization admins can inspect, export, and purge session media/derived artifacts.
  - *Security Safeguards (Sec. 8(5)):* Encryption in transit (TLS), private storage encryption at rest, Argon2id, RBAC, and audit trails.
- **GDPR / Enterprise Data Processing:** Supports tenant-isolated storage, configurable retention windows, and immutable audit trails (`audit_logs`).
