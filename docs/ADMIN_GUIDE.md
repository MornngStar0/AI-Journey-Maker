# Administrator Guide — AI Journey Maker

## Organization Management
- **Member Invitations & Roles:** Navigate to **Organization Admin -> Members** to invite team members with least-privilege roles (`admin`, `ba`, `scrum_master`, `qa_lead`, `tester`, `reviewer`, `viewer`).
- **Retention Policies:** Configure automatic retention windows (`media_retention_days`, `derived_retention_days`, `audit_retention_days`) under **Organization Admin -> Retention**.
- **Audit Logs:** Review all authentication, role change, approval, export, and purge events in **Organization Admin -> Audit History** or via `GET /api/v1/audit-logs`.
- **AI Provider Configuration:** Set `AI_PROVIDER` (`openai`, `gemini`, `anthropic`, `local_dev`) and server-side keys strictly via deployment environment secrets. Never configure provider secrets in browser clients.
