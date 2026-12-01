# ADR-002: Shared Capture Protocol Across Platforms

- **Status:** Accepted
- **Context:** Capture signals originate from Chrome MV3 extensions, Tauri desktop agents, React Native mobile apps, and meeting integrations, each with different OS capabilities.
- **Decision:** Standardize on one versioned JSON Schema (`packages/capture-protocol`) defining a common event envelope (`event_id`, `session_id`, `source_id`, `platform`, `event_type`, `sequence_number`, `occurred_at`, `relative_time_ms`, `element`, `action`, `redaction`, `payload`).
- **Consequences:** One ingestion API, one timeline synchronization engine, and uniform redaction validation regardless of capture client. Platform-specific capabilities and limitations are declared per `capture_source`.
