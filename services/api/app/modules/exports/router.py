import io
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Literal, Optional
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
from app.modules.auth.dependencies import OrgContext, get_current_user, get_org_context, require_org_role
from app.modules.uploads.storage import get_storage_backend
from app.security.rbac import EXPORT_CREATE_ROLES

router = APIRouter(tags=["exports"])

FORMAT_META = {
    "pdf": ("pdf", "application/pdf"),
    "json": ("json", "application/json"),
    "markdown": ("md", "text/markdown; charset=utf-8"),
    "csv": ("csv", "text/csv; charset=utf-8"),
}


class ExportCreateRequest(BaseModel):
    format: Literal["pdf", "json", "markdown", "csv"] = "pdf"


class ExportRead(BaseModel):
    id: UUID
    organization_id: UUID
    version_id: UUID
    format: str
    status: str
    file_size_bytes: Optional[int]
    error_message: Optional[str]
    requested_by: UUID
    completed_at: Optional[datetime]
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
    payload: Optional[ExportCreateRequest] = None,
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

    fmt = payload.format if payload else "pdf"
    exp = Export(
        organization_id=ctx.organization_id,
        version_id=ver.id,
        format=fmt,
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
        metadata={"version_id": str(ver.id), "format": fmt},
    )
    db.commit()
    db.refresh(exp)

    settings = get_settings()
    if settings.CELERY_TASK_ALWAYS_EAGER or fmt != "pdf":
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
    content_bytes = storage.get_bytes(exp.storage_key)
    ext, media_type = FORMAT_META.get(exp.format, ("pdf", "application/pdf"))
    return Response(
        content=content_bytes,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="journey-{exp.id}.{ext}"'},
    )


@router.get("/clients/browser-extension/download")
def download_browser_extension(_user=Depends(get_current_user)) -> Response:
    """Packages the built Chrome MV3 extension (manifest.json + dist/) into a downloadable ZIP."""
    ext_dir = Path(__file__).resolve().parents[5] / "apps" / "browser-extension"
    manifest_path = ext_dir / "manifest.json"
    dist_dir = ext_dir / "dist"
    if not manifest_path.exists() or not dist_dir.exists():
        raise AppError(
            "CLIENT_BUNDLE_UNAVAILABLE",
            "Browser extension bundle is not built yet. Run npm run build in apps/browser-extension.",
            status.HTTP_404_NOT_FOUND,
        )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(manifest_path, arcname="manifest.json")
        for file_path in sorted(dist_dir.rglob("*")):
            if file_path.is_file():
                rel = file_path.relative_to(ext_dir)
                zf.write(file_path, arcname=str(rel).replace("\\", "/"))
    return Response(
        content=buf.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="ai-journey-maker-chrome-extension.zip"'},
    )
