# Database Design — AI Journey Maker

## 1. Design Principles

- **Engine:** PostgreSQL 16+
- **ORM & Migrations:** SQLAlchemy 2.x + Alembic (no production `create_all`).
- **Keys & Timestamps:** UUIDv4 primary keys; all timestamps `TIMESTAMPTZ` in UTC.
- **Tenant Isolation:** Every tenant-owned table includes `organization_id` (indexed) and enforces PostgreSQL Row-Level Security (`ENABLE ROW LEVEL SECURITY`) keyed on `current_setting('app.current_org_id', true)::uuid`.
- **Immutability & Evidence Separation:**
  - `workflow_versions` freezes approved versions (`is_immutable = true`).
  - `workflow_steps` keeps `observed_result` and `expected_result` as distinct nullable columns.
  - `evidence_links` stores typed references (`transcript_segment`, `screenshot`, `capture_event`, `media_timestamp`, `manual_annotation`) separately from steps.

## 2. Core Entity Relationship Diagram

```mermaid
erDiagram
    organizations ||--o{ memberships : has
    users ||--o{ memberships : joins
    organizations ||--o{ invitations : sends
    organizations ||--o{ projects : owns
    projects ||--o{ application_environments : defines
    projects ||--o{ capture_sessions : contains
    capture_sessions ||--o{ capture_sources : registers
    capture_sessions ||--o{ media_assets : stores
    capture_sessions ||--o{ transcript_segments : yields
    capture_sessions ||--o{ capture_events : ingests
    capture_sessions ||--o{ screenshots : extracts
    screenshots ||--o{ visual_analysis_results : analyzes
    capture_sessions ||--o{ sync_anchors : aligns
    capture_sessions ||--o{ processing_jobs : runs
    projects ||--o{ workflows : owns
    workflows ||--o{ workflow_versions : versions
    workflow_versions ||--o{ workflow_steps : contains
    workflow_versions ||--o{ workflow_edges : connects
    workflow_steps ||--o{ evidence_links : cites
    workflow_versions ||--o{ review_records : undergoes
    workflow_versions ||--o{ comments : receives
    workflow_versions ||--o{ exports : produces
    organizations ||--o{ audit_logs : logs
    organizations ||--o{ retention_policies : configures
    organizations ||--o{ notifications : dispatches
    organizations ||--o{ integration_connections : connects
```

## 3. Complete Table Inventory (27 Required Entities)

1. `organizations` — `id`, `name`, `slug` (unique), `plan_tier`, `settings` (JSONB), `created_at`, `updated_at`
2. `users` — `id`, `email` (unique), `password_hash`, `full_name`, `is_active`, `is_verified`, `last_login_at`, `created_at`, `updated_at`
3. `user_sessions` — Refresh token family & revocation ledger (`id`, `user_id`, `token_hash`, `family_id`, `expires_at`, `revoked_at`, `user_agent`, `ip_address`)
4. `memberships` — `id`, `organization_id`, `user_id`, `role`, `status`, `created_at` (unique `(organization_id, user_id)`)
5. `invitations` — `id`, `organization_id`, `email`, `role`, `token_hash`, `invited_by`, `expires_at`, `accepted_at`
6. `projects` — `id`, `organization_id`, `name`, `slug`, `description`, `status` (`active`, `archived`), `created_by`
7. `application_environments` — `id`, `organization_id`, `project_id`, `name`, `env_type`, `base_url`, `metadata_json`
8. `capture_sessions` — `id`, `organization_id`, `project_id`, `environment_id`, `title`, `status`, `consent_confirmed`, `recording_notice_shown`, `started_at`, `ended_at`, `created_by`
9. `capture_sources` — `id`, `organization_id`, `session_id`, `platform`, `source_name`, `device_info` (JSONB), `capabilities` (JSONB), `status`, `clock_offset_ms`
10. `media_assets` — `id`, `organization_id`, `session_id`, `source_id`, `asset_type`, `storage_key`, `original_filename`, `mime_type`, `file_size_bytes`, `sha256_checksum`, `duration_ms`, `upload_status`
11. `transcript_segments` — `id`, `organization_id`, `session_id`, `media_asset_id`, `segment_index`, `speaker_label`, `text`, `start_ms`, `end_ms`, `confidence`, `search_vector` (`tsvector` on PG)
12. `capture_events` — `id`, `organization_id`, `session_id`, `source_id`, `event_id` (client UUID), `platform`, `event_type`, `sequence_number`, `occurred_at`, `relative_time_ms`, `normalized_time_ms`, `page_url`, `page_title`, `element_json`, `action_json`, `screenshot_id`, `redaction_json`, `payload_json`
13. `screenshots` — `id`, `organization_id`, `session_id`, `source_id`, `media_asset_id`, `storage_key`, `captured_at`, `relative_time_ms`, `normalized_time_ms`, `perceptual_hash`, `width`, `height`, `ocr_text`, `is_keyframe`
14. `visual_analysis_results` — `id`, `organization_id`, `screenshot_id`, `session_id`, `provider`, `model_name`, `prompt_version`, `detected_screen_name`, `ui_elements` (JSONB), `summary_text`, `confidence`
15. `sync_anchors` — `id`, `organization_id`, `session_id`, `source_id`, `source_time_ms`, `session_time_ms`, `offset_ms`, `alignment_method`, `confidence`, `anchor_metadata` (JSONB)
16. `processing_jobs` — `id`, `organization_id`, `session_id`, `status`, `current_stage`, `stage_states` (JSONB), `progress_pct` (nullable), `error_message`, `correlation_id`, `started_at`, `completed_at`
17. `workflows` — `id`, `organization_id`, `project_id`, `environment_id`, `source_session_id`, `name`, `module`, `summary`, `status`, `current_version_id`, `search_vector`
18. `workflow_versions` — `id`, `organization_id`, `workflow_id`, `version_number`, `schema_version`, `status` (`draft`, `in_review`, `changes_requested`, `approved`, `rejected`), `is_immutable`, `ai_metadata` (JSONB), `validation_report` (JSONB), `created_by`, `approved_by`, `approved_at`
19. `workflow_steps` — `id`, `organization_id`, `version_id`, `step_key`, `sequence_number`, `node_type`, `title`, `actor`, `module`, `action`, `observed_result`, `expected_result`, `preconditions` (JSONB), `postconditions` (JSONB), `business_rules` (JSONB), `branch_conditions` (JSONB), `unknowns` (JSONB), `confidence`, `review_status`, `position_x`, `position_y`
20. `workflow_edges` — `id`, `organization_id`, `version_id`, `source_step_id`, `target_step_id`, `edge_type`, `label`, `condition_expression`
21. `evidence_links` — `id`, `organization_id`, `session_id`, `version_id`, `step_id`, `evidence_type`, `target_id`, `media_timestamp_ms`, `excerpt`, `confidence`, `created_by`
22. `review_records` — `id`, `organization_id`, `version_id`, `reviewer_id`, `decision`, `summary_notes`, `created_at`
23. `comments` — `id`, `organization_id`, `version_id`, `step_id`, `author_id`, `body`, `resolved`, `created_at`
24. `exports` — `id`, `organization_id`, `version_id`, `format`, `status`, `storage_key`, `file_size_bytes`, `error_message`, `requested_by`, `completed_at`
25. `notifications` — `id`, `organization_id`, `user_id`, `category`, `title`, `body`, `link_url`, `read_at`, `created_at`
26. `audit_logs` — `id`, `organization_id`, `actor_user_id`, `action`, `resource_type`, `resource_id`, `ip_address`, `metadata` (JSONB), `created_at`
27. `retention_policies` — `id`, `organization_id`, `media_retention_days`, `derived_retention_days`, `audit_retention_days`, `auto_purge_enabled`, `updated_by`
28. `integration_connections` — `id`, `organization_id`, `provider`, `display_name`, `status`, `config_metadata` (JSONB), `created_by`

## 4. Row-Level Security (RLS) Strategy

In PostgreSQL migrations, every tenant-scoped table enables RLS:
```sql
ALTER TABLE projects ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation_projects ON projects
  USING (
    current_setting('app.rls_bypass', true) = 'true'
    OR organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid
  );
```
During authenticated requests, FastAPI sets `SET LOCAL app.current_org_id = :org_id` inside the DB transaction after verifying membership. Auth/login lookups before org context use explicit parameterized user lookup with `app.rls_bypass = 'true'` only inside the dedicated auth repository method.
