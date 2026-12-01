# ADR-004: Defense-in-Depth Multi-Tenant Isolation

- **Status:** Accepted
- **Context:** Enterprise KT recordings, screenshots, and workflows are highly confidential and must never leak across organizations.
- **Decision:** Enforce tenant isolation at three layers: (1) API dependency checking active `Membership` for `X-Organization-Id`; (2) explicit `organization_id` filtering in every repository method; (3) PostgreSQL Row-Level Security (`SET LOCAL app.current_org_id`) in database transactions.
- **Consequences:** Even a missed filter in a query cannot read another tenant's rows on PostgreSQL.
