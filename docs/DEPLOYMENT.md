# Deployment & Operations Guide — AI Journey Maker

## 1. Recommended Production Topology

- **Frontend (`apps/web`):** Containerized Next.js server (Cloud Run / ECS / Kubernetes / Vercel).
- **Backend API (`services/api`):** Stateless FastAPI Uvicorn/Gunicorn containers behind TLS load balancer.
- **Workers (`services/worker`):** Dedicated Celery worker pools scaled per queue (`ingestion,media,transcription`, `vision,synchronization,ai_workflow`, `exports`).
- **Database:** Managed PostgreSQL 16 with automated daily snapshots + PITR WAL archiving.
- **Broker/Cache:** Managed Redis 7 (TLS enabled).
- **Object Storage:** Private S3-compatible bucket (AWS S3 / GCS / Cloudflare R2 / MinIO) with Server-Side Encryption, CORS restricted to frontend/extension origins, and lifecycle rules matching `retention_policies`.

## 2. Database Migrations & Rollback

- Always run `alembic upgrade head` in a pre-deploy migration job before rolling new API/Worker containers.
- Maintain backward-compatible schema changes (expand-and-contract) so zero-downtime rollbacks work cleanly via `alembic downgrade -1` when necessary.

## 3. Backup & Restore

- `infrastructure/scripts/backup_db.sh` creates compressed custom-format dumps (`pg_dump -Fc`).
- `infrastructure/scripts/restore_db.sh` restores into a clean target database and verifies Alembic head revision.
