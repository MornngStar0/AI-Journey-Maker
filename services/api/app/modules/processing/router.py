from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal, get_db
from app.core.exceptions import AppError
from app.core.logging import request_id_ctx
from app.models.capture import CaptureSession, ProcessingJob
from app.modules.audit.service import record_audit_log
from app.modules.auth.dependencies import OrgContext, get_org_context, require_org_role
from app.security.rbac import CAPTURE_WRITE_ROLES

router = APIRouter(tags=["processing"])


class ProcessingJobRead(BaseModel):
    id: UUID
    organization_id: UUID
    session_id: UUID
    status: str
    current_stage: str | None
    stage_states: dict[str, Any]
    progress_pct: int | None
    error_message: str | None
    correlation_id: str
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime


def _to_job_read(job: ProcessingJob) -> ProcessingJobRead:
    return ProcessingJobRead(
        id=job.id,
        organization_id=job.organization_id,
        session_id=job.session_id,
        status=job.status,
        current_stage=job.current_stage,
        stage_states=job.stage_states,
        progress_pct=job.progress_pct,
        error_message=job.error_message,
        correlation_id=job.correlation_id,
        started_at=job.started_at,
        completed_at=job.completed_at,
        created_at=job.created_at,
    )


def _run_pipeline_bg(job_id: UUID) -> None:
    from services.worker.pipelines.orchestrator import execute_processing_job

    db = SessionLocal()
    try:
        execute_processing_job(db, job_id)
    finally:
        db.close()


def _dispatch_job(job: ProcessingJob, background_tasks: BackgroundTasks) -> None:
    settings = get_settings()
    if settings.CELERY_TASK_ALWAYS_EAGER:
        from services.worker.pipelines.orchestrator import execute_processing_job
        db = SessionLocal()
        try:
            execute_processing_job(db, job.id)
        finally:
            db.close()
        return

    try:
        from services.worker.tasks.pipeline_tasks import run_session_pipeline_task

        run_session_pipeline_task.delay(str(job.id))
    except Exception:
        # Fallback to FastAPI background task if Redis broker is not running locally
        background_tasks.add_task(_run_pipeline_bg, job.id)


@router.post("/sessions/{session_id}/process", response_model=ProcessingJobRead, status_code=status.HTTP_202_ACCEPTED)
def start_processing(
    session_id: UUID,
    background_tasks: BackgroundTasks,
    ctx: OrgContext = Depends(require_org_role(CAPTURE_WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> ProcessingJobRead:
    sess = db.execute(
        select(CaptureSession).where(
            CaptureSession.id == session_id, CaptureSession.organization_id == ctx.organization_id
        )
    ).scalar_one_or_none()
    if not sess:
        raise AppError("NOT_FOUND", "Capture session not found.", status.HTTP_404_NOT_FOUND)

    job = ProcessingJob(
        organization_id=ctx.organization_id,
        session_id=sess.id,
        status="queued",
        current_stage="upload_validation",
        stage_states={},
        progress_pct=None,
        correlation_id=request_id_ctx.get() or str(uuid4()),
    )
    db.add(job)
    sess.status = "processing"
    record_audit_log(
        db,
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user.id,
        action="processing.started",
        resource_type="processing_job",
        resource_id=str(job.id),
        metadata={"session_id": str(sess.id)},
    )
    db.commit()
    db.refresh(job)

    _dispatch_job(job, background_tasks)
    db.refresh(job)
    return _to_job_read(job)


@router.get("/jobs", response_model=list[ProcessingJobRead])
def list_jobs(
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
) -> list[ProcessingJobRead]:
    rows = (
        db.execute(
            select(ProcessingJob)
            .where(ProcessingJob.organization_id == ctx.organization_id)
            .order_by(ProcessingJob.created_at.desc())
            .limit(100)
        )
        .scalars()
        .all()
    )
    return [_to_job_read(j) for j in rows]


@router.get("/jobs/{job_id}", response_model=ProcessingJobRead)
def get_job(
    job_id: UUID,
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
) -> ProcessingJobRead:
    job = db.execute(
        select(ProcessingJob).where(ProcessingJob.id == job_id, ProcessingJob.organization_id == ctx.organization_id)
    ).scalar_one_or_none()
    if not job:
        raise AppError("NOT_FOUND", "Processing job not found.", status.HTTP_404_NOT_FOUND)
    return _to_job_read(job)


@router.post("/jobs/{job_id}/retry", response_model=ProcessingJobRead)
def retry_job(
    job_id: UUID,
    background_tasks: BackgroundTasks,
    ctx: OrgContext = Depends(require_org_role(CAPTURE_WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> ProcessingJobRead:
    job = db.execute(
        select(ProcessingJob).where(ProcessingJob.id == job_id, ProcessingJob.organization_id == ctx.organization_id)
    ).scalar_one_or_none()
    if not job:
        raise AppError("NOT_FOUND", "Processing job not found.", status.HTTP_404_NOT_FOUND)
    if job.status not in {"failed", "cancelled"}:
        raise AppError("INVALID_STATE", "Only failed or cancelled jobs can be retried.", status.HTTP_400_BAD_REQUEST)

    job.status = "queued"
    job.error_message = None
    db.commit()
    _dispatch_job(job, background_tasks)
    db.refresh(job)
    return _to_job_read(job)


@router.post("/jobs/{job_id}/cancel", response_model=ProcessingJobRead)
def cancel_job(
    job_id: UUID,
    ctx: OrgContext = Depends(require_org_role(CAPTURE_WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> ProcessingJobRead:
    job = db.execute(
        select(ProcessingJob).where(ProcessingJob.id == job_id, ProcessingJob.organization_id == ctx.organization_id)
    ).scalar_one_or_none()
    if not job:
        raise AppError("NOT_FOUND", "Processing job not found.", status.HTTP_404_NOT_FOUND)
    if job.status in {"completed", "cancelled"}:
        return _to_job_read(job)
    job.status = "cancelled"
    db.commit()
    db.refresh(job)
    return _to_job_read(job)
