import base64
import hashlib
import io
import json
import zipfile
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db, set_rls_org_context, utcnow
from app.core.exceptions import AppError
from app.models.identity import Membership, User
from app.models.capture import (
    ApplicationEnvironment,
    CaptureEvent,
    CaptureSession,
    CaptureSource,
    MediaAsset,
    Project,
    Screenshot,
    TranscriptSegment,
)
from app.modules.audit.service import record_audit_log
from app.modules.auth.dependencies import OrgContext, get_current_user, get_org_context, require_org_role
from app.modules.capture.schemas import (
    PLATFORM_CAPABILITIES,
    CaptureEventBatchRequest,
    CaptureEventBatchResponse,
    CaptureSessionCreate,
    CaptureSessionRead,
    CaptureSessionUpdate,
    CaptureSourceCreate,
    CaptureSourceRead,
    ScreenshotRead,
    ScreenshotUploadRequest,
)
from app.modules.uploads.storage import build_storage_key, get_storage_backend
from app.security.rbac import CAPTURE_WRITE_ROLES

router = APIRouter(prefix="/sessions", tags=["capture"])


def _to_session_read(db: Session, sess: CaptureSession) -> CaptureSessionRead:
    sources = (
        db.execute(
            select(CaptureSource)
            .where(CaptureSource.session_id == sess.id, CaptureSource.organization_id == sess.organization_id)
            .order_by(CaptureSource.created_at.asc())
        )
        .scalars()
        .all()
    )
    event_count = db.execute(
        select(func.count()).select_from(CaptureEvent).where(CaptureEvent.session_id == sess.id)
    ).scalar_one()
    screenshot_count = db.execute(
        select(func.count()).select_from(Screenshot).where(Screenshot.session_id == sess.id)
    ).scalar_one()
    transcript_count = db.execute(
        select(func.count()).select_from(TranscriptSegment).where(TranscriptSegment.session_id == sess.id)
    ).scalar_one()
    return CaptureSessionRead(
        id=sess.id,
        organization_id=sess.organization_id,
        project_id=sess.project_id,
        environment_id=sess.environment_id,
        title=sess.title,
        description=sess.description,
        status=sess.status,
        consent_confirmed=sess.consent_confirmed,
        recording_notice_shown=sess.recording_notice_shown,
        started_at=sess.started_at,
        ended_at=sess.ended_at,
        created_by=sess.created_by,
        created_at=sess.created_at,
        updated_at=sess.updated_at,
        sources=[
            CaptureSourceRead(
                id=s.id,
                session_id=s.session_id,
                platform=s.platform,
                source_name=s.source_name,
                device_info=s.device_info,
                capabilities=s.capabilities,
                status=s.status,
                clock_offset_ms=s.clock_offset_ms,
                created_at=s.created_at,
            )
            for s in sources
        ],
        event_count=event_count,
        screenshot_count=screenshot_count,
        transcript_count=transcript_count,
    )


@router.get("/platform-capabilities")
def get_platform_capabilities() -> dict[str, dict]:
    return PLATFORM_CAPABILITIES


@router.post("", response_model=CaptureSessionRead, status_code=status.HTTP_201_CREATED)
def create_session(
    payload: CaptureSessionCreate,
    ctx: OrgContext = Depends(require_org_role(CAPTURE_WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> CaptureSessionRead:
    if not payload.consent_confirmed:
        raise AppError(
            "CONSENT_REQUIRED",
            "Explicit capture consent must be confirmed before creating a session.",
            status.HTTP_400_BAD_REQUEST,
        )
    proj = db.execute(
        select(Project).where(Project.id == payload.project_id, Project.organization_id == ctx.organization_id)
    ).scalar_one_or_none()
    if not proj:
        raise AppError("NOT_FOUND", "Project not found.", status.HTTP_404_NOT_FOUND)
    env = db.execute(
        select(ApplicationEnvironment).where(
            ApplicationEnvironment.id == payload.environment_id,
            ApplicationEnvironment.project_id == proj.id,
            ApplicationEnvironment.organization_id == ctx.organization_id,
        )
    ).scalar_one_or_none()
    if not env:
        raise AppError("NOT_FOUND", "Environment not found in project.", status.HTTP_404_NOT_FOUND)

    sess = CaptureSession(
        organization_id=ctx.organization_id,
        project_id=proj.id,
        environment_id=env.id,
        title=payload.title.strip(),
        description=payload.description,
        status="draft",
        consent_confirmed=payload.consent_confirmed,
        recording_notice_shown=payload.recording_notice_shown,
        created_by=ctx.user.id,
    )
    db.add(sess)
    record_audit_log(
        db,
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user.id,
        action="capture_session.created",
        resource_type="capture_session",
        resource_id=str(sess.id),
        ip_address=ctx.ip_address,
    )
    db.commit()
    db.refresh(sess)
    return _to_session_read(db, sess)


@router.get("", response_model=list[CaptureSessionRead])
def list_sessions(
    project_id: UUID | None = Query(None),
    status_filter: str | None = Query(None, alias="status"),
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
) -> list[CaptureSessionRead]:
    stmt = select(CaptureSession).where(CaptureSession.organization_id == ctx.organization_id)
    if project_id:
        stmt = stmt.where(CaptureSession.project_id == project_id)
    if status_filter:
        stmt = stmt.where(CaptureSession.status == status_filter)
    rows = db.execute(stmt.order_by(CaptureSession.created_at.desc()).limit(100)).scalars().all()
    return [_to_session_read(db, s) for s in rows]


@router.get("/{session_id}", response_model=CaptureSessionRead)
def get_session(
    session_id: UUID,
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
) -> CaptureSessionRead:
    sess = db.execute(
        select(CaptureSession).where(
            CaptureSession.id == session_id, CaptureSession.organization_id == ctx.organization_id
        )
    ).scalar_one_or_none()
    if not sess:
        raise AppError("NOT_FOUND", "Capture session not found.", status.HTTP_404_NOT_FOUND)
    return _to_session_read(db, sess)


@router.patch("/{session_id}", response_model=CaptureSessionRead)
def update_session(
    session_id: UUID,
    payload: CaptureSessionUpdate,
    ctx: OrgContext = Depends(require_org_role(CAPTURE_WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> CaptureSessionRead:
    sess = db.execute(
        select(CaptureSession).where(
            CaptureSession.id == session_id, CaptureSession.organization_id == ctx.organization_id
        )
    ).scalar_one_or_none()
    if not sess:
        raise AppError("NOT_FOUND", "Capture session not found.", status.HTTP_404_NOT_FOUND)

    if payload.title is not None:
        sess.title = payload.title.strip()
    if payload.description is not None:
        sess.description = payload.description
    if payload.status is not None:
        sess.status = payload.status
        if payload.status == "active" and sess.started_at is None:
            sess.started_at = utcnow()
        if payload.status in {"completing", "completed"} and sess.ended_at is None:
            sess.ended_at = utcnow()
    db.commit()
    db.refresh(sess)
    return _to_session_read(db, sess)


@router.get("/{session_id}/extension-context")
def get_session_extension_context(
    session_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Resolve organization context for an authenticated extension given only a session_id."""
    set_rls_org_context(db, None, bypass=True)
    sess = db.execute(select(CaptureSession).where(CaptureSession.id == session_id)).scalar_one_or_none()
    if not sess:
        raise AppError("NOT_FOUND", "Capture session not found.", status.HTTP_404_NOT_FOUND)
    membership = db.execute(
        select(Membership).where(
            Membership.organization_id == sess.organization_id,
            Membership.user_id == user.id,
            Membership.status == "active",
        )
    ).scalar_one_or_none()
    if not membership:
        raise AppError("FORBIDDEN_ORGANIZATION", "You do not have access to this session.", status.HTTP_403_FORBIDDEN)
    return {
        "session_id": str(sess.id),
        "organization_id": str(sess.organization_id),
        "title": sess.title,
        "status": sess.status,
    }


@router.post("/{session_id}/sources", response_model=CaptureSourceRead, status_code=status.HTTP_201_CREATED)
def register_source(
    session_id: UUID,
    payload: CaptureSourceCreate,
    ctx: OrgContext = Depends(require_org_role(CAPTURE_WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> CaptureSourceRead:
    sess = db.execute(
        select(CaptureSession).where(
            CaptureSession.id == session_id, CaptureSession.organization_id == ctx.organization_id
        )
    ).scalar_one_or_none()
    if not sess:
        raise AppError("NOT_FOUND", "Capture session not found.", status.HTTP_404_NOT_FOUND)

    caps = payload.capabilities if payload.capabilities is not None else PLATFORM_CAPABILITIES.get(payload.platform, {})
    src = CaptureSource(
        organization_id=ctx.organization_id,
        session_id=sess.id,
        platform=payload.platform,
        source_name=payload.source_name.strip(),
        device_info=payload.device_info,
        capabilities=caps,
        status="active",
        clock_offset_ms=payload.clock_offset_ms,
        started_at=utcnow(),
    )
    db.add(src)
    if sess.status == "draft":
        sess.status = "active"
        sess.started_at = sess.started_at or utcnow()
    db.commit()
    db.refresh(src)
    return CaptureSourceRead(
        id=src.id,
        session_id=src.session_id,
        platform=src.platform,
        source_name=src.source_name,
        device_info=src.device_info,
        capabilities=src.capabilities,
        status=src.status,
        clock_offset_ms=src.clock_offset_ms,
        created_at=src.created_at,
    )


@router.post("/{session_id}/events/batch", response_model=CaptureEventBatchResponse)
def ingest_event_batch(
    session_id: UUID,
    payload: CaptureEventBatchRequest,
    ctx: OrgContext = Depends(require_org_role(CAPTURE_WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> CaptureEventBatchResponse:
    sess = db.execute(
        select(CaptureSession).where(
            CaptureSession.id == session_id, CaptureSession.organization_id == ctx.organization_id
        )
    ).scalar_one_or_none()
    if not sess:
        raise AppError("NOT_FOUND", "Capture session not found.", status.HTTP_404_NOT_FOUND)

    valid_source_ids = set(
        db.execute(
            select(CaptureSource.id).where(
                CaptureSource.session_id == session_id,
                CaptureSource.organization_id == ctx.organization_id,
            )
        )
        .scalars()
        .all()
    )

    accepted = 0
    duplicates = 0
    seen_in_batch: set[tuple[UUID, UUID]] = set()

    for ev in payload.events:
        if ev.session_id != session_id:
            raise AppError("SESSION_MISMATCH", "Event session_id does not match URL session.", status.HTTP_400_BAD_REQUEST)
        if ev.source_id not in valid_source_ids:
            raise AppError("UNKNOWN_SOURCE", f"Capture source {ev.source_id} is not registered in this session.", status.HTTP_400_BAD_REQUEST)

        key = (ev.source_id, ev.event_id)
        if key in seen_in_batch:
            duplicates += 1
            continue
        seen_in_batch.add(key)

        exists = db.execute(
            select(CaptureEvent.id).where(
                CaptureEvent.session_id == session_id,
                CaptureEvent.source_id == ev.source_id,
                CaptureEvent.event_id == ev.event_id,
            )
        ).scalar_one_or_none()
        if exists:
            duplicates += 1
            continue

        row = CaptureEvent(
            organization_id=ctx.organization_id,
            session_id=session_id,
            source_id=ev.source_id,
            event_id=ev.event_id,
            platform=ev.platform,
            event_type=ev.event_type,
            sequence_number=ev.sequence_number,
            occurred_at=ev.occurred_at,
            relative_time_ms=ev.relative_time_ms,
            page_url=ev.page_url,
            page_title=ev.page_title,
            element_json=ev.element.model_dump() if ev.element else None,
            action_json=ev.action.model_dump(),
            redaction_json=ev.redaction.model_dump(),
            payload_json=ev.payload,
        )
        db.add(row)
        accepted += 1

    db.commit()
    return CaptureEventBatchResponse(accepted=accepted, duplicates_ignored=duplicates)


@router.post("/{session_id}/screenshots", response_model=ScreenshotRead, status_code=status.HTTP_201_CREATED)
def upload_screenshot(
    session_id: UUID,
    payload: ScreenshotUploadRequest,
    ctx: OrgContext = Depends(require_org_role(CAPTURE_WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> ScreenshotRead:
    sess = db.execute(
        select(CaptureSession).where(
            CaptureSession.id == session_id, CaptureSession.organization_id == ctx.organization_id
        )
    ).scalar_one_or_none()
    if not sess:
        raise AppError("NOT_FOUND", "Capture session not found.", status.HTTP_404_NOT_FOUND)

    shot_id = uuid4()
    storage_key = build_storage_key(
        organization_id=str(ctx.organization_id),
        project_id=str(sess.project_id),
        session_id=str(sess.id),
        asset_type="screenshots",
        asset_id=str(shot_id),
        filename=payload.filename,
    )
    storage = get_storage_backend()
    phash: str | None = None

    if payload.image_base64:
        raw_b64 = payload.image_base64.split(",", 1)[-1]
        try:
            image_bytes = base64.b64decode(raw_b64, validate=True)
        except Exception:
            raise AppError("INVALID_IMAGE", "Invalid base64 image payload.", status.HTTP_400_BAD_REQUEST)
        storage.put_bytes(storage_key, image_bytes, "image/png")
        phash = hashlib.sha256(image_bytes).hexdigest()[:16]
    else:
        # Placeholder 1x1 transparent PNG if metadata-only screenshot registered without image body
        tiny_png = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
        )
        storage.put_bytes(storage_key, tiny_png, "image/png")
        phash = hashlib.sha256(tiny_png).hexdigest()[:16]

    shot = Screenshot(
        id=shot_id,
        organization_id=ctx.organization_id,
        session_id=sess.id,
        source_id=payload.source_id,
        storage_key=storage_key,
        captured_at=utcnow(),
        relative_time_ms=payload.relative_time_ms,
        perceptual_hash=phash,
        width=payload.width,
        height=payload.height,
        ocr_text=payload.ocr_text,
        is_keyframe=False,
    )
    db.add(shot)
    db.commit()
    db.refresh(shot)
    settings = get_settings()
    dl_url = storage.generate_presigned_download_url(
        shot.storage_key, str(shot.id), settings.SIGNED_URL_EXPIRE_SECONDS
    )
    return ScreenshotRead(
        id=shot.id,
        session_id=shot.session_id,
        source_id=shot.source_id,
        storage_key=shot.storage_key,
        relative_time_ms=shot.relative_time_ms,
        normalized_time_ms=shot.normalized_time_ms,
        width=shot.width,
        height=shot.height,
        ocr_text=shot.ocr_text,
        is_keyframe=shot.is_keyframe,
        download_url=dl_url,
        created_at=shot.created_at,
    )


@router.get("/{session_id}/screenshots", response_model=list[ScreenshotRead])
def list_session_screenshots(
    session_id: UUID,
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
) -> list[ScreenshotRead]:
    rows = (
        db.execute(
            select(Screenshot)
            .where(Screenshot.session_id == session_id, Screenshot.organization_id == ctx.organization_id)
            .order_by(Screenshot.relative_time_ms.asc())
        )
        .scalars()
        .all()
    )
    return [
        ScreenshotRead(
            id=s.id,
            session_id=s.session_id,
            source_id=s.source_id,
            storage_key=s.storage_key,
            relative_time_ms=s.relative_time_ms,
            normalized_time_ms=s.normalized_time_ms,
            width=s.width,
            height=s.height,
            ocr_text=s.ocr_text,
            is_keyframe=s.is_keyframe,
            download_url=None,
            created_at=s.created_at,
        )
        for s in rows
    ]


@router.get("/{session_id}/events")
def list_session_events(
    session_id: UUID,
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = (
        db.execute(
            select(CaptureEvent)
            .where(CaptureEvent.session_id == session_id, CaptureEvent.organization_id == ctx.organization_id)
            .order_by(CaptureEvent.sequence_number.asc())
        )
        .scalars()
        .all()
    )
    return [
        {
            "id": str(e.id),
            "event_id": str(e.event_id),
            "source_id": str(e.source_id),
            "platform": e.platform,
            "event_type": e.event_type,
            "sequence_number": e.sequence_number,
            "relative_time_ms": e.relative_time_ms,
            "normalized_time_ms": e.normalized_time_ms,
            "page_url": e.page_url,
            "page_title": e.page_title,
            "element": e.element_json,
            "action": e.action_json,
        }
        for e in rows
    ]


@router.get("/{session_id}/transcript")
def list_session_transcript(
    session_id: UUID,
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = (
        db.execute(
            select(TranscriptSegment)
            .where(
                TranscriptSegment.session_id == session_id,
                TranscriptSegment.organization_id == ctx.organization_id,
            )
            .order_by(TranscriptSegment.start_ms.asc())
        )
        .scalars()
        .all()
    )
    return [
        {
            "id": str(t.id),
            "segment_index": t.segment_index,
            "speaker_label": t.speaker_label,
            "text": t.text,
            "start_ms": t.start_ms,
            "end_ms": t.end_ms,
            "confidence": t.confidence,
        }
        for t in rows
    ]


@router.get("/{session_id}/assets")
def list_session_assets(
    session_id: UUID,
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
) -> list[dict]:
    sess = db.execute(
        select(CaptureSession).where(
            CaptureSession.id == session_id, CaptureSession.organization_id == ctx.organization_id
        )
    ).scalar_one_or_none()
    if not sess:
        raise AppError("NOT_FOUND", "Capture session not found.", status.HTTP_404_NOT_FOUND)

    assets = (
        db.execute(
            select(MediaAsset)
            .where(MediaAsset.session_id == session_id, MediaAsset.organization_id == ctx.organization_id)
            .order_by(MediaAsset.created_at.desc())
        )
        .scalars()
        .all()
    )
    settings = get_settings()
    storage = get_storage_backend()
    return [
        {
            "id": str(a.id),
            "asset_type": a.asset_type,
            "original_filename": a.original_filename,
            "mime_type": a.mime_type,
            "file_size_bytes": a.file_size_bytes,
            "upload_status": a.upload_status,
            "download_url": (
                storage.generate_presigned_download_url(a.storage_key, str(a.id), settings.SIGNED_URL_EXPIRE_SECONDS)
                if a.upload_status == "ready"
                else None
            ),
            "created_at": a.created_at.isoformat(),
        }
        for a in assets
    ]


@router.get("/{session_id}/bundle")
def download_session_bundle(
    session_id: UUID,
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
) -> Response:
    sess = db.execute(
        select(CaptureSession).where(
            CaptureSession.id == session_id, CaptureSession.organization_id == ctx.organization_id
        )
    ).scalar_one_or_none()
    if not sess:
        raise AppError("NOT_FOUND", "Capture session not found.", status.HTTP_404_NOT_FOUND)

    events = (
        db.execute(
            select(CaptureEvent)
            .where(CaptureEvent.session_id == session_id, CaptureEvent.organization_id == ctx.organization_id)
            .order_by(CaptureEvent.sequence_number.asc())
        )
        .scalars()
        .all()
    )
    transcripts = (
        db.execute(
            select(TranscriptSegment)
            .where(
                TranscriptSegment.session_id == session_id,
                TranscriptSegment.organization_id == ctx.organization_id,
            )
            .order_by(TranscriptSegment.start_ms.asc())
        )
        .scalars()
        .all()
    )
    shots = (
        db.execute(
            select(Screenshot)
            .where(Screenshot.session_id == session_id, Screenshot.organization_id == ctx.organization_id)
            .order_by(Screenshot.relative_time_ms.asc())
        )
        .scalars()
        .all()
    )

    storage = get_storage_backend()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "session.json",
            json.dumps(
                {
                    "id": str(sess.id),
                    "title": sess.title,
                    "status": sess.status,
                    "created_at": sess.created_at.isoformat(),
                },
                indent=2,
            ),
        )
        zf.writestr(
            "events.json",
            json.dumps(
                [
                    {
                        "event_id": str(e.event_id),
                        "platform": e.platform,
                        "event_type": e.event_type,
                        "sequence_number": e.sequence_number,
                        "relative_time_ms": e.relative_time_ms,
                        "normalized_time_ms": e.normalized_time_ms,
                        "page_url": e.page_url,
                        "page_title": e.page_title,
                        "element": e.element_json,
                        "action": e.action_json,
                    }
                    for e in events
                ],
                indent=2,
            ),
        )
        transcript_lines = [
            f"[{t.start_ms}ms - {t.end_ms}ms] {t.speaker_label or 'Speaker'}: {t.text}"
            for t in transcripts
        ]
        zf.writestr("transcript.txt", "\n".join(transcript_lines))
        for idx, shot in enumerate(shots, start=1):
            if storage.exists(shot.storage_key):
                zf.writestr(f"screenshots/shot_{idx:03d}_{shot.relative_time_ms}ms.png", storage.get_bytes(shot.storage_key))

    return Response(
        content=buf.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="session-{sess.id}-bundle.zip"'},
    )
