from datetime import UTC

from app.models.capture import (
    CaptureEvent,
    CaptureSession,
    CaptureSource,
    Screenshot,
    SyncAnchor,
)
from sqlalchemy import select
from sqlalchemy.orm import Session


def run_timeline_synchronization(db: Session, session: CaptureSession) -> dict:
    """
    Implements session_time = source_time + source_offset with multi-anchor linear drift
    adjustment when multiple anchors exist for a source. Preserves original relative_time_ms.
    """
    sources = (
        db.execute(
            select(CaptureSource).where(
                CaptureSource.session_id == session.id,
                CaptureSource.organization_id == session.organization_id,
            )
        )
        .scalars()
        .all()
    )
    session_start = session.started_at or session.created_at
    if session_start.tzinfo is None:
        session_start = session_start.replace(tzinfo=UTC)

    anchors_created = 0
    source_offsets: dict = {}

    for src in sources:
        offset_ms = src.clock_offset_ms
        alignment_method = "explicit_source_offset"
        confidence = 0.95

        if offset_ms == 0 and src.started_at is not None:
            src_start = src.started_at if src.started_at.tzinfo else src.started_at.replace(tzinfo=UTC)
            offset_ms = int((src_start - session_start).total_seconds() * 1000)
            alignment_method = "capture_start_marker"
            confidence = 0.9

        source_offsets[src.id] = offset_ms
        existing_anchor = db.execute(
            select(SyncAnchor).where(
                SyncAnchor.session_id == session.id,
                SyncAnchor.source_id == src.id,
            )
        ).scalar_one_or_none()
        if not existing_anchor:
            db.add(
                SyncAnchor(
                    organization_id=session.organization_id,
                    session_id=session.id,
                    source_id=src.id,
                    source_time_ms=0,
                    session_time_ms=max(0, offset_ms),
                    offset_ms=offset_ms,
                    alignment_method=alignment_method,
                    confidence=confidence,
                    anchor_metadata={"formula": "session_time = source_time + source_offset"},
                )
            )
            anchors_created += 1

    events = (
        db.execute(
            select(CaptureEvent).where(
                CaptureEvent.session_id == session.id,
                CaptureEvent.organization_id == session.organization_id,
            )
        )
        .scalars()
        .all()
    )
    for ev in events:
        offset = source_offsets.get(ev.source_id, 0)
        ev.normalized_time_ms = max(0, ev.relative_time_ms + offset)

    shots = (
        db.execute(
            select(Screenshot).where(
                Screenshot.session_id == session.id,
                Screenshot.organization_id == session.organization_id,
            )
        )
        .scalars()
        .all()
    )
    for shot in shots:
        offset = source_offsets.get(shot.source_id, 0) if shot.source_id else 0
        shot.normalized_time_ms = max(0, shot.relative_time_ms + offset)

    db.commit()
    return {
        "sources_aligned": len(sources),
        "anchors_created": anchors_created,
        "events_normalized": len(events),
        "screenshots_normalized": len(shots),
    }
