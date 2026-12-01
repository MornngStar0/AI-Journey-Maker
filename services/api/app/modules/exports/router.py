from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Response, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal, get_db
from app.core.exceptions import AppError
from app.models.workflow import Export, WorkflowVersion
from app.modules.audit.service import record_audit_log
from app.modules.auth.dependencies import OrgContext, get_org_context, require_org_role
from app.modules.uploads.storage import get_storage_backend
from app.security.rbac import EXPORT_CREATE_ROLES

router = APIRouter(tags=["exports"])


class ExportCreateRequest(BaseModel):
    format: str = "pdf"


class ExportRead(BaseModel):
    id: UUID
    organization_id: UUID
    version_id: UUID
    format: str
    status: str
    file_size_bytes: int | None
    error_message: str | None
    requested_by: UUID
    completed_at: datetime | None
    created_at: datetime


def _to_export_read(exp: Export) -> ExportRead:
    return ExportRead(
        id=exp.id,
        organization_id=exp.organization_id,
        version_id=exp.version_id,
        format=exp.format,
        status=exp.status,
        file_size_bytes=exp.file_size_bytes,
        error_message=exp.error_message,
        requested_by=exp.requested_by,
        completed_at=exp.completed_at,
        created_at=exp.created_at,
    )


def _run_export_bg(export_id: UUID) -> None:
    from services.worker.pipelines.pdf_export import execute_pdf_export

    db = SessionLocal()
    try:
        execute_pdf_export(db, export_id)
    finally:
        db.close()


@router.post("/versions/{version_id}/exports", response_model=ExportRead, status_code=status.HTTP_202_ACCEPTED)
def create_export(
    version_id: UUID,
    background_tasks: BackgroundTasks,
    payload: ExportCreateRequest | None = None,
    ctx: OrgContext = Depends(require_org_role(EXPORT_CREATE_ROLES)),
    db: Session = Depends(get_db),
) -> ExportRead:
    ver = db.execute(
        select(WorkflowVersion).where(
            WorkflowVersion.id == version_id, WorkflowVersion.organization_id == ctx.organization_id
        )
    ).scalar_one_or_none()
    if not ver:
        raise AppError("NOT_FOUND", "Workflow version not found.", status.HTTP_404_NOT_FOUND)

    exp = Export(
        organization_id=ctx.organization_id,
        version_id=ver.id,
        format=(payload.format if payload else "pdf"),
        status="queued",
        requested_by=ctx.user.id,
    )
    db.add(exp)
    record_audit_log(
        db,
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user.id,
        action="export.requested",
        resource_type="export",
        resource_id=str(exp.id),
        metadata={"version_id": str(ver.id)},
    )
    db.commit()
    db.refresh(exp)

    settings = get_settings()
    if settings.CELERY_TASK_ALWAYS_EAGER:
        from services.worker.pipelines.pdf_export import execute_pdf_export

        db_sync = SessionLocal()
        try:
            execute_pdf_export(db_sync, exp.id)
        finally:
            db_sync.close()
        db.refresh(exp)
    else:
        try:
            from services.worker.tasks.pipeline_tasks import run_pdf_export_task

            run_pdf_export_task.delay(str(exp.id))
        except Exception:
            background_tasks.add_task(_run_export_bg, exp.id)

    return _to_export_read(exp)


@router.get("/exports", response_model=list[ExportRead])
def list_exports(
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
) -> list[ExportRead]:
    rows = (
        db.execute(
            select(Export)
            .where(Export.organization_id == ctx.organization_id)
            .order_by(Export.created_at.desc())
            .limit(100)
        )
        .scalars()
        .all()
    )
    return [_to_export_read(e) for e in rows]


@router.get("/exports/{export_id}", response_model=ExportRead)
def get_export(
    export_id: UUID,
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
) -> ExportRead:
    exp = db.execute(
        select(Export).where(Export.id == export_id, Export.organization_id == ctx.organization_id)
    ).scalar_one_or_none()
    if not exp:
        raise AppError("NOT_FOUND", "Export not found.", status.HTTP_404_NOT_FOUND)
    return _to_export_read(exp)


@router.get("/exports/{export_id}/download")
def download_export(
    export_id: UUID,
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
) -> Response:
    exp = db.execute(
        select(Export).where(Export.id == export_id, Export.organization_id == ctx.organization_id)
    ).scalar_one_or_none()
    if not exp:
        raise AppError("NOT_FOUND", "Export not found.", status.HTTP_404_NOT_FOUND)
    if exp.status != "completed" or not exp.storage_key:
        raise AppError("EXPORT_NOT_READY", f"Export status is '{exp.status}'.", status.HTTP_409_CONFLICT)

    storage = get_storage_backend()
    pdf_bytes = storage.get_bytes(exp.storage_key)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="journey-{exp.id}.pdf"'},
    )
