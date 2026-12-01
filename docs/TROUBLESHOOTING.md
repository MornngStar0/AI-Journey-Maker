# Troubleshooting Guide — AI Journey Maker

| Symptom | Likely Cause | Resolution |
|---|---|---|
| `401 Unauthorized` on API calls | Expired access token or missing cookie | Call `POST /api/v1/auth/refresh` or re-login; verify `CORS_ORIGINS` matches frontend URL. |
| `403 Forbidden` / empty list across orgs | Missing `X-Organization-Id` header or user not a member | Ensure frontend organization selector sends valid `X-Organization-Id` where user holds active membership. |
| Upload stays in `pending` | Client didn't call `POST /uploads/{id}/complete` or SHA-256 mismatch | Check browser network tab for S3 PUT errors and verify `complete` endpoint response. |
| Processing stuck in `queued` | Celery worker not running or Redis unreachable | Check `docker compose logs worker` and verify `REDIS_URL`. |
| PDF export fails | Playwright Chromium binary missing in worker container | Run `playwright install chromium` inside worker environment or verify Dockerfile layer. |
| Chrome extension events queued offline | API unreachable or session paused/ended | Open extension popup to inspect pending queue count and retry upload once API connectivity resumes. |
