# Role-Based Access Control (RBAC) — AI Journey Maker

Authorization is enforced on the backend via FastAPI dependency guards (`require_org_role(...)`) on every protected endpoint. Hiding UI controls is strictly advisory UX and never relied upon for security.

## Role Permission Matrix

| Capability | Owner | Admin | BA | Scrum Master | QA Lead | Tester | Reviewer | Viewer |
|---|---|---|---|---|---|---|---|---|
| Org settings, billing & retention | Yes | Read/Edit* | No | No | No | No | No | No |
| Manage members & invitations | Yes | Yes | No | No | No | No | No | No |
| View audit logs | Yes | Yes | No | No | No | No | No | No |
| Create / archive projects & envs | Yes | Yes | Create | Read | Read | Read | Read | Read |
| Create capture sessions & upload | Yes | Yes | Yes | Yes | Yes | No | No | No |
| Trigger AI processing & retries | Yes | Yes | Yes | No | Yes | No | No | No |
| Edit draft workflows (Journey Builder) | Yes | Yes | Yes | No | Yes | No | Comment/Edit | No |
| Approve / Reject / Publish versions | Yes | Yes | No | No | Yes | No | Recommend | No |
| View published QA journeys | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| Report issues on journey steps | Yes | Yes | Yes | Yes | Yes | Yes | Yes | No |
| Export PDF documentation | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Read-only** |

\* `owner` exclusively controls organization deletion and ownership transfer; `admin` manages members, projects, and retention settings.  
\*\* `viewer` can download previously exported PDFs for approved versions.
