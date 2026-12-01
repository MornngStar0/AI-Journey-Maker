# Production Deployment & Rollback Checklist

1. **Secrets:** Inject `JWT_SECRET_KEY`, `DATABASE_URL`, `REDIS_URL`, `S3_*`, and `AI_PROVIDER` keys via Secret Manager. Never bake `.env` into Docker images.
2. **Migrations:** Run `alembic upgrade head` prior to shifting traffic.
3. **Health Checks:** Verify `/health/live` and `/health/ready` return `200 OK`.
4. **Workers:** Ensure Celery workers are listening on all 7 queues (`ingestion`, `media`, `transcription`, `vision`, `synchronization`, `ai_workflow`, `exports`).
5. **Rollback:** Shift ingress back to previous image tag; if schema rollback is required, execute `alembic downgrade -1` only after verifying backward compatibility.
