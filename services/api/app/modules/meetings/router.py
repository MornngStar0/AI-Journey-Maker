import json
import re
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db, utcnow
from app.core.exceptions import AppError
from app.models.capture import (
    CaptureSession,
    CaptureSource,
    MediaAsset,
    TranscriptSegment,
)
from app.modules.auth.dependencies import OrgContext, require_org_role
from app.security.rbac import CAPTURE_WRITE_ROLES

router = APIRouter(prefix="/meetings", tags=["meetings"])


class LiveMeetingStartRequest(BaseModel):
    session_id: UUID
    provider: Literal["dev_mock", "browser_media", "zoom", "teams"] = "dev_mock"
    meeting_title: str = Field(default="Live KT Meeting", max_length=200)
    meeting_url: str | None = Field(default=None, max_length=512)


class LiveMeetingStatusResponse(BaseModel):
    source_id: UUID
    session_id: UUID
    provider: str
    status: str
    mode: str
    message: str


class TranscriptUploadRequest(BaseModel):
    session_id: UUID
    media_asset_id: UUID | None = None
    format: Literal["txt", "vtt", "srt", "json"] = "txt"
    content: str = Field(min_length=1, max_length=500_000)


def parse_transcript_content(fmt: str, content: str) -> list[dict]:
    segments: list[dict] = []
    if fmt == "json":
        parsed = json.loads(content)
        if not isinstance(parsed, list):
            raise ValueError("JSON transcript must be a list of segments")
        for idx, item in enumerate(parsed):
            segments.append(
                {
                    "segment_index": idx,
                    "speaker_label": item.get("speaker") or item.get("speaker_label") or "Speaker",
                    "text": str(item.get("text", "")).strip(),
                    "start_ms": int(item.get("start_ms", idx * 5000)),
                    "end_ms": int(item.get("end_ms", (idx + 1) * 5000)),
                    "confidence": float(item.get("confidence", 0.95)),
                }
            )
        return [s for s in segments if s["text"]]

    if fmt in {"vtt", "srt"}:
        blocks = re.split(r"\r?\n\r?\n", content.strip())
        idx = 0
        time_re = re.compile(r"(\d{2}):(\d{2}):(\d{2})[.,](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[.,](\d{3})")
        for block in blocks:
            lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
            if not lines or lines[0].upper().startswith("WEBVTT"):
                continue
            m = None
            text_lines = []
            for ln in lines:
                match = time_re.search(ln)
                if match and m is None:
                    m = match
                elif not ln.isdigit() or m is not None:
                    text_lines.append(ln)
            if m and text_lines:
                h1, m1, s1, ms1, h2, m2, s2, ms2 = map(int, m.groups())
                start_ms = ((h1 * 3600) + (m1 * 60) + s1) * 1000 + ms1
                end_ms = ((h2 * 3600) + (m2 * 60) + s2) * 1000 + ms2
                raw_text = " ".join(text_lines)
                speaker = "Speaker"
                if ":" in raw_text[:32]:
                    parts = raw_text.split(":", 1)
                    speaker = parts[0].strip()
                    raw_text = parts[1].strip()
                segments.append(
                    {
                        "segment_index": idx,
                        "speaker_label": speaker,
                        "text": raw_text,
                        "start_ms": start_ms,
                        "end_ms": max(end_ms, start_ms + 500),
                        "confidence": 0.92,
                    }
                )
                idx += 1
        if segments:
            return segments

    # Plain text fallback (supports `[00:12] BA: text` or line-by-line)
    lines = [ln.strip() for ln in content.splitlines() if ln.strip()]
    for idx, ln in enumerate(lines):
        speaker = "Speaker"
        body = ln
        if ":" in ln[:35]:
            sp, rest = ln.split(":", 1)
            if rest.strip():
                speaker = sp.strip()
                body = rest.strip()
        segments.append(
            {
                "segment_index": idx,
                "speaker_label": speaker,
                "text": body,
                "start_ms": idx * 5000,
                "end_ms": (idx + 1) * 5000,
                "confidence": 0.90,
            }
        )
    return segments


@router.post("/live", response_model=LiveMeetingStatusResponse, status_code=status.HTTP_201_CREATED)
def start_live_meeting(
    payload: LiveMeetingStartRequest,
    ctx: OrgContext = Depends(require_org_role(CAPTURE_WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> LiveMeetingStatusResponse:
    settings = get_settings()
    sess = db.execute(
        select(CaptureSession).where(
            CaptureSession.id == payload.session_id, CaptureSession.organization_id == ctx.organization_id
        )
    ).scalar_one_or_none()
    if not sess:
        raise AppError("NOT_FOUND", "Capture session not found.", status.HTTP_404_NOT_FOUND)

    if payload.provider == "zoom" and not settings.ZOOM_CLIENT_ID:
        raise AppError(
            "PROVIDER_CREDENTIALS_MISSING",
            "Zoom OAuth credentials (ZOOM_CLIENT_ID / ZOOM_CLIENT_SECRET) are not configured. Use dev_mock or browser_media in development.",
            status.HTTP_422_UNPROCESSABLE_ENTITY,
        )
    if payload.provider == "teams" and not settings.TEAMS_CLIENT_ID:
        raise AppError(
            "PROVIDER_CREDENTIALS_MISSING",
            "Microsoft Teams credentials (TEAMS_CLIENT_ID / TEAMS_CLIENT_SECRET) are not configured. Use dev_mock or browser_media in development.",
            status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    src = CaptureSource(
        organization_id=ctx.organization_id,
        session_id=sess.id,
        platform="meeting",
        source_name=f"{payload.meeting_title} ({payload.provider})",
        device_info={"provider": payload.provider, "meeting_url": payload.meeting_url},
        capabilities={"live_audio": True, "mode": "development_mock" if payload.provider == "dev_mock" else "authorized"},
        status="recording",
        started_at=utcnow(),
    )
    db.add(src)
    if sess.status == "draft":
        sess.status = "active"
        sess.started_at = sess.started_at or utcnow()
    db.commit()
    db.refresh(src)
    mode = "development_mock" if payload.provider == "dev_mock" else "live_authorized"
    return LiveMeetingStatusResponse(
        source_id=src.id,
        session_id=sess.id,
        provider=payload.provider,
        status="recording",
        mode=mode,
        message=(
            "Development mock live meeting stream started (no external meeting API called)."
            if payload.provider == "dev_mock"
            else f"Live meeting capture started via {payload.provider}."
        ),
    )


@router.post("/{source_id}/stop", response_model=LiveMeetingStatusResponse)
def stop_live_meeting(
    source_id: UUID,
    ctx: OrgContext = Depends(require_org_role(CAPTURE_WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> LiveMeetingStatusResponse:
    src = db.execute(
        select(CaptureSource).where(
            CaptureSource.id == source_id,
            CaptureSource.organization_id == ctx.organization_id,
            CaptureSource.platform == "meeting",
        )
    ).scalar_one_or_none()
    if not src:
        raise AppError("NOT_FOUND", "Meeting capture source not found.", status.HTTP_404_NOT_FOUND)
    src.status = "completed"
    src.ended_at = utcnow()
    db.commit()
    provider = str(src.device_info.get("provider", "dev_mock"))
    return LiveMeetingStatusResponse(
        source_id=src.id,
        session_id=src.session_id,
        provider=provider,
        status="completed",
        mode="development_mock" if provider == "dev_mock" else "live_authorized",
        message="Live meeting capture stopped.",
    )


@router.post("/upload", status_code=status.HTTP_201_CREATED)
def upload_meeting_transcript(
    payload: TranscriptUploadRequest,
    ctx: OrgContext = Depends(require_org_role(CAPTURE_WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    sess = db.execute(
        select(CaptureSession).where(
            CaptureSession.id == payload.session_id, CaptureSession.organization_id == ctx.organization_id
        )
    ).scalar_one_or_none()
    if not sess:
        raise AppError("NOT_FOUND", "Capture session not found.", status.HTTP_404_NOT_FOUND)

    if payload.media_asset_id:
        asset = db.execute(
            select(MediaAsset).where(
                MediaAsset.id == payload.media_asset_id,
                MediaAsset.session_id == sess.id,
                MediaAsset.organization_id == ctx.organization_id,
            )
        ).scalar_one_or_none()
        if not asset:
            raise AppError("NOT_FOUND", "Referenced media asset not found.", status.HTTP_404_NOT_FOUND)

    try:
        parsed_segments = parse_transcript_content(payload.format, payload.content)
    except Exception as exc:
        raise AppError("INVALID_TRANSCRIPT", f"Could not parse transcript: {exc}", status.HTTP_400_BAD_REQUEST)

    for seg in parsed_segments:
        db.add(
            TranscriptSegment(
                organization_id=ctx.organization_id,
                session_id=sess.id,
                media_asset_id=payload.media_asset_id,
                segment_index=seg["segment_index"],
                speaker_label=seg["speaker_label"],
                text=seg["text"],
                start_ms=seg["start_ms"],
                end_ms=seg["end_ms"],
                confidence=seg["confidence"],
            )
        )
    db.commit()
    return {"session_id": str(sess.id), "segments_created": len(parsed_segments)}
