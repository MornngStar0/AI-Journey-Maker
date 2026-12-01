# Security Architecture — AI Journey Maker

## 1. Threat Model & Mitigations

| Threat | Control |
|---|---|
| Cross-tenant data exposure | Org membership verification on every route + PostgreSQL RLS (`SET LOCAL app.current_org_id`) |
| Credential stuffing / brute force | Argon2id password hashing, IP+email sliding-window rate limiting, temporary account lockout |
| Session / Refresh token theft | Short-lived JWT (15m), rotating opaque refresh tokens stored as SHA-256 hashes, reuse-detection family revocation |
| Path traversal in uploads/exports | UUID-keyed storage paths (`orgs/{org}/projects/{proj}/...`), sanitized basenames, MIME + size validation |
| Indirect prompt injection via KT audio/DOM | Strict untrusted-data framing in prompts, zero arbitrary tool execution, Pydantic schema + DB ID allowlist validation |
| Secret leakage | All AI/S3/JWT keys loaded strictly from server env; never sent to web/extension/mobile clients; `.env` gitignored |
| XSS / Clickjacking / CSRF | Security response headers (`CSP`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`), HttpOnly SameSite cookies |
| Unauthorized media access | Private S3 buckets + short-lived signed URLs (300s) + RBAC check before issuing download URL |

## 2. Capture Privacy Boundaries

- Browser extension never reads `password`, `hidden`, `cc-*` fields, `document.cookie`, `localStorage` tokens, or excluded domains.
- Desktop and mobile capture require explicit OS permission prompts and display a persistent visible recording indicator.
- Sensitive fields logged as `[REDACTED]` with redaction rule metadata only.

## 3. Malware Scanning Integration Point

`services/api/app/modules/uploads/scanner.py` exposes a `MalwareScanner` interface (`NoopDevScanner` in dev, ClamAV/ICAP-ready hook for production) invoked during `POST /uploads/{id}/complete` before an asset becomes `ready`.
