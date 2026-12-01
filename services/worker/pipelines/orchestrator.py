from collections.abc import Callable
from uuid import UUID

from app.core.database import set_rls_org_context, utcnow
from app.core.logging import get_logger, job_id_ctx, session_id_ctx
from app.core.telemetry import StageTimer, metrics
from app.models.capture import CaptureSession, ProcessingJob
from sqlalchemy import select
from sqlalchemy.orm import Session

from services.worker.pipelines.ai_workflow_stage import run_ai_workflow_generation
from services.worker.pipelines.media_stages import (
    run_audio_extraction,
    run_keyframe_extraction,
    run_transcription,
    run_upload_validation,
)
from services.worker.pipelines.sync_stage import run_timeline_synchronization
from services.worker.pipelines.vision_stages import run_ocr, run_visual_analysis

logger = get_logger(__name__)

PIPELINE_STAGES: list[tuple[str, Callable[[Session, CaptureSession], dict]]] = [
    ("upload_validation", run_upload_validation),
    ("audio_extraction", run_audio_extraction),
    ("transcription", run_transcription),
    ("keyframe_extraction", run_keyframe_extraction),
    ("ocr", run_ocr),
    ("visual_analysis", run_visual_analysis),
    ("timeline_synchronization", run_timeline_synchronization),
    ("ai_workflow_extraction", run_ai_workflow_generation),
]


def execute_processing_job(db: Session, job_id: UUID) -> ProcessingJob:
    set_rls_org_context(db, None, bypass=True)
    job = db.execute(select(ProcessingJob).where(ProcessingJob.id == job_id)).scalar_one()
    set_rls_org_context(db, job.organization_id, bypass=False)

    sess = db.execute(select(CaptureSession).where(CaptureSession.id == job.session_id)).scalar_one()
    tok_s = session_id_ctx.set(str(sess.id))
    tok_j = job_id_ctx.set(str(job.id))

    try:
        if job.status == "cancelled":
            return job

        job.status = "running"
        job.started_at = job.started_at or utcnow()
        job.error_message = None
        sess.status = "processing"
        stages = dict(job.stage_states or {})
        db.commit()

        total_stages = len(PIPELINE_STAGES)
        for idx, (stage_name, stage_fn) in enumerate(PIPELINE_STAGES, start=1):
            db.refresh(job)
            if job.status == "cancelled":
                return job

            prev = stages.get(stage_name, {})
            if prev.get("status") == "completed":
                # Resume cleanly without re-running completed upstream stages
                continue

            job.current_stage = stage_name
            stages[stage_name] = {
                "status": "running",
                "started_at": utcnow().isoformat(),
                "completed_at": None,
                "error": None,
            }
            job.stage_states = dict(stages)
            db.commit()

            try:
                with StageTimer(f"pipeline.stage.{stage_name}.ms"):
                    summary = stage_fn(db, sess)
                stages[stage_name] = {
                    "status": "completed",
                    "started_at": stages[stage_name]["started_at"],
                    "completed_at": utcnow().isoformat(),
                    "error": None,
                    "summary": summary,
                }
                job.stage_states = dict(stages)
                job.progress_pct = int((idx / total_stages) * 100)
                db.commit()
                metrics.inc(f"pipeline.stage.{stage_name}.success")
            except Exception as exc:
                logger.exception("Pipeline stage failed", extra={"extra_data": {"stage": stage_name}})
                stages[stage_name] = {
                    "status": "failed",
                    "started_at": stages[stage_name]["started_at"],
                    "completed_at": utcnow().isoformat(),
                    "error": str(exc),
                }
                job.stage_states = dict(stages)
                job.status = "failed"
                job.error_message = f"Stage '{stage_name}' failed: {exc}"
                sess.status = "failed"
                db.commit()
                metrics.inc(f"pipeline.stage.{stage_name}.failed")
                return job

        job.status = "completed"
        job.current_stage = "draft_ready"
        job.progress_pct = 100
        job.completed_at = utcnow()
        sess.status = "completed"
        db.commit()
        metrics.inc("pipeline.jobs.completed")
        return job
    finally:
        session_id_ctx.reset(tok_s)
        job_id_ctx.reset(tok_j)
