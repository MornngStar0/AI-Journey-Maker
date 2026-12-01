from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.capture import CaptureSession, ProcessingJob, Project, TranscriptSegment
from app.models.identity import AuditLog
from app.models.workflow import Workflow, WorkflowStep, WorkflowVersion
from app.modules.auth.dependencies import OrgContext, get_org_context

router = APIRouter(tags=["search"])


@router.get("/search")
def search_knowledge(
    q: str = Query(..., min_length=1, max_length=200),
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
) -> dict:
    term = f"%{q.strip()}%"
    projects = (
        db.execute(
            select(Project).where(
                Project.organization_id == ctx.organization_id,
                or_(Project.name.ilike(term), Project.description.ilike(term)),
            ).limit(10)
        )
        .scalars()
        .all()
    )
    workflows = (
        db.execute(
            select(Workflow).where(
                Workflow.organization_id == ctx.organization_id,
                or_(Workflow.name.ilike(term), Workflow.module.ilike(term), Workflow.summary.ilike(term)),
            ).limit(20)
        )
        .scalars()
        .all()
    )
    steps = (
        db.execute(
            select(WorkflowStep).where(
                WorkflowStep.organization_id == ctx.organization_id,
                or_(WorkflowStep.title.ilike(term), WorkflowStep.action.ilike(term)),
            ).limit(20)
        )
        .scalars()
        .all()
    )
    transcripts = (
        db.execute(
            select(TranscriptSegment).where(
                TranscriptSegment.organization_id == ctx.organization_id,
                TranscriptSegment.text.ilike(term),
            ).limit(20)
        )
        .scalars()
        .all()
    )
    return {
        "query": q,
        "projects": [{"id": str(p.id), "name": p.name, "status": p.status} for p in projects],
        "workflows": [{"id": str(w.id), "name": w.name, "module": w.module, "status": w.status, "current_version_id": str(w.current_version_id) if w.current_version_id else None} for w in workflows],
        "steps": [{"id": str(s.id), "version_id": str(s.version_id), "title": s.title, "action": s.action} for s in steps],
        "transcripts": [{"id": str(t.id), "session_id": str(t.session_id), "speaker": t.speaker_label, "text": t.text, "start_ms": t.start_ms} for t in transcripts],
    }


@router.get("/dashboard/summary")
def dashboard_summary(
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
) -> dict:
    org_id = ctx.organization_id
    project_count = db.execute(select(func.count()).select_from(Project).where(Project.organization_id == org_id, Project.status == "active")).scalar_one()
    active_sessions = db.execute(select(func.count()).select_from(CaptureSession).where(CaptureSession.organization_id == org_id, CaptureSession.status == "active")).scalar_one()
    processing_sessions = db.execute(select(func.count()).select_from(ProcessingJob).where(ProcessingJob.organization_id == org_id, ProcessingJob.status.in_(["queued", "running"]))).scalar_one()
    generated_workflows = db.execute(select(func.count()).select_from(Workflow).where(Workflow.organization_id == org_id)).scalar_one()
    pending_reviews = db.execute(select(func.count()).select_from(WorkflowVersion).where(WorkflowVersion.organization_id == org_id, WorkflowVersion.status.in_(["draft", "in_review", "changes_requested"]))).scalar_one()

    recent_projects = db.execute(select(Project).where(Project.organization_id == org_id).order_by(Project.updated_at.desc()).limit(5)).scalars().all()
    recent_activities = db.execute(select(AuditLog).where(AuditLog.organization_id == org_id).order_by(AuditLog.created_at.desc()).limit(10)).scalars().all()
    recent_jobs = db.execute(select(ProcessingJob).where(ProcessingJob.organization_id == org_id).order_by(ProcessingJob.created_at.desc()).limit(5)).scalars().all()

    return {
        "counts": {
            "projects": project_count,
            "active_sessions": active_sessions,
            "processing_sessions": processing_sessions,
            "generated_workflows": generated_workflows,
            "pending_reviews": pending_reviews,
        },
        "recent_projects": [{"id": str(p.id), "name": p.name, "status": p.status, "updated_at": p.updated_at.isoformat()} for p in recent_projects],
        "recent_activities": [{"id": str(a.id), "action": a.action, "resource_type": a.resource_type, "created_at": a.created_at.isoformat()} for a in recent_activities],
        "recent_jobs": [{"id": str(j.id), "session_id": str(j.session_id), "status": j.status, "current_stage": j.current_stage, "progress_pct": j.progress_pct} for j in recent_jobs],
    }
