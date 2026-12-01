# ADR-005: Stage-Resumable Background Processing with Celery & Redis

- **Status:** Accepted
- **Context:** Video transcription, keyframe extraction, OCR, AI generation, and Playwright PDF rendering are long-running and prone to transient external failures.
- **Decision:** Route asynchronous workloads through dedicated Celery queues (`ingestion`, `media`, `transcription`, `vision`, `synchronization`, `ai_workflow`, `exports`) and persist per-stage status and artifacts in `processing_jobs.stage_states`.
- **Consequences:** Bounded retries with exponential backoff and safe stage resumption without re-running expensive upstream stages (e.g., OCR failure does not re-run transcription).
