# Shared Capture Protocol v1.0 — AI Journey Maker

The Shared Capture Protocol ensures that **Web**, **Desktop**, **Android**, **iOS**, and **Meeting** capture clients emit identical, schema-validated event envelopes to `POST /api/v1/sessions/{id}/events/batch`.

## 1. Normalized Event Envelope

```json
{
  "event_id": "550e8400-e29b-41d4-a716-446655440000",
  "session_id": "6ba7b810-9dad-11d1-80b4-00c04fd430c8",
  "source_id": "6ba7b811-9dad-11d1-80b4-00c04fd430c8",
  "platform": "web",
  "event_type": "click",
  "sequence_number": 1,
  "occurred_at": "2026-12-01T13:45:00.123Z",
  "relative_time_ms": 1200,
  "page_url": "https://qa.example.com/employees",
  "page_title": "Employee Management",
  "element": {
    "label": "Add Employee",
    "role": "button",
    "accessible_name": "Add Employee"
  },
  "action": {
    "type": "click",
    "description": "User selected Add Employee"
  },
  "screenshot_ref": null,
  "redaction": {
    "applied": true,
    "rules": ["password_mask", "token_strip"]
  },
  "payload": {}
}
```

## 2. Enumerations & Constraints

- **Supported `platform`:** `web`, `desktop`, `android`, `ios`, `meeting`.
- **Supported `event_type`:** `navigation`, `click`, `input`, `selection`, `scroll`, `form_submit`, `screen_change`, `window_change`, `app_change`, `screenshot`, `custom`.
- **Payload Guardrails:**
  - `sequence_number` >= 0 (monotonic per `source_id`).
  - `relative_time_ms` >= 0.
  - `payload` serialized JSON <= 16 KB per event; max 500 events per batch; max 2 MB HTTP body.
- **Privacy & Redaction Rules:**
  - Raw values of `input[type=password]`, credit-card fields, `autocomplete="cc-*"`, Bearer tokens, cookies, and hidden inputs MUST NEVER be transmitted; clients record `{ "redacted": true, "field_type": "password" }` and list applied rules in `redaction.rules`.
- **Delivery Guarantees:**
  - Clients persist events locally in durable storage (`chrome.storage.local` / SQLite / AsyncStorage) before network upload.
  - Uploads use `Idempotency-Key` and `(session_id, source_id, event_id)` deduplication on the server so retries never duplicate events.
