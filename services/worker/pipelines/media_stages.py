import hashlib
import shutil
import subprocess
import tempfile
from pathlib import Path
from uuid import uuid4

from app.core.config import get_settings
from app.core.database import utcnow
from app.models.capture import (
    CaptureSession,
    MediaAsset,
    Screenshot,
    TranscriptSegment,
)
from app.modules.uploads.storage import build_storage_key, get_storage_backend
from sqlalchemy import select
from sqlalchemy.orm import Session


def run_upload_validation(db: Session, session: CaptureSession) -> dict:
    assets = (
        db.execute(
            select(MediaAsset).where(
                MediaAsset.session_id == session.id,
                MediaAsset.organization_id == session.organization_id,
            )
        )
        .scalars()
        .all()
    )
    storage = get_storage_backend()
    ready_count = 0
    for asset in assets:
        if asset.upload_status == "ready" and storage.exists(asset.storage_key):
            ready_count += 1
    return {"media_assets_total": len(assets), "media_assets_ready": ready_count}


def run_audio_extraction(db: Session, session: CaptureSession) -> dict:
    """
    Extracts normalized 16kHz mono WAV when FFmpeg is installed and video/audio assets exist.
    In environments without FFmpeg, gracefully records audio metadata without failing non-audio sessions.
    """
    assets = (
        db.execute(
            select(MediaAsset).where(
                MediaAsset.session_id == session.id,
                MediaAsset.organization_id == session.organization_id,
                MediaAsset.upload_status == "ready",
                MediaAsset.asset_type.in_(["video", "audio"]),
            )
        )
        .scalars()
        .all()
    )
    ffmpeg_bin = shutil.which("ffmpeg")
    extracted = 0
    if ffmpeg_bin and assets:
        storage = get_storage_backend()
        for asset in assets:
            with tempfile.TemporaryDirectory() as tmpdir:
                in_path = Path(tmpdir) / asset.original_filename
                out_path = Path(tmpdir) / "audio.wav"
                in_path.write_bytes(storage.get_bytes(asset.storage_key))
                proc = subprocess.run(
                    [ffmpeg_bin, "-y", "-i", str(in_path), "-vn", "-ac", "1", "-ar", "16000", str(out_path)],
                    capture_output=True,
                    timeout=120,
                )
                if proc.returncode == 0 and out_path.exists():
                    extracted += 1
    return {
        "ffmpeg_available": bool(ffmpeg_bin),
        "media_assets_checked": len(assets),
        "audio_tracks_extracted": extracted,
    }


def run_transcription(db: Session, session: CaptureSession) -> dict:
    """
    Generates transcript segments if none were explicitly uploaded yet and audio/video assets exist.
    Preserves uploaded transcripts idempotently.
    """
    existing = (
        db.execute(
            select(TranscriptSegment).where(
                TranscriptSegment.session_id == session.id,
                TranscriptSegment.organization_id == session.organization_id,
            )
        )
        .scalars()
        .all()
    )
    if existing:
        return {"source": "existing_or_uploaded", "segment_count": len(existing)}

    assets = (
        db.execute(
            select(MediaAsset).where(
                MediaAsset.session_id == session.id,
                MediaAsset.organization_id == session.organization_id,
                MediaAsset.upload_status == "ready",
                MediaAsset.asset_type.in_(["video", "audio"]),
            )
        )
        .scalars()
        .all()
    )
    if not assets:
        return {"source": "none", "segment_count": 0}

    settings = get_settings()
    if settings.WHISPER_MODE == "local_dev":
        # Create an honest, clearly labeled placeholder transcript notice when media has no uploaded transcript in dev mode
        seg = TranscriptSegment(
            organization_id=session.organization_id,
            session_id=session.id,
            media_asset_id=assets[0].id,
            segment_index=0,
            speaker_label="System Notice",
            text=(
                f"Uploaded media '{assets[0].original_filename}' queued in local_dev transcription mode "
                f"(configure Whisper/OpenAI STT for automated speech-to-text)."
            ),
            start_ms=0,
            end_ms=assets[0].duration_ms or 5000,
            confidence=0.5,
        )
        db.add(seg)
        db.commit()
        return {"source": "local_dev_notice", "segment_count": 1}

    return {"source": settings.WHISPER_MODE, "segment_count": 0}


def run_keyframe_extraction(db: Session, session: CaptureSession) -> dict:
    """
    Extracts keyframes from uploaded video when FFmpeg is present, and deduplicates screenshots by hash.
    """
    existing_shots = (
        db.execute(
            select(Screenshot).where(
                Screenshot.session_id == session.id,
                Screenshot.organization_id == session.organization_id,
            )
        )
        .scalars()
        .all()
    )
    seen_hashes: set[str] = {s.perceptual_hash for s in existing_shots if s.perceptual_hash}

    ffmpeg_bin = shutil.which("ffmpeg")
    video_assets = (
        db.execute(
            select(MediaAsset).where(
                MediaAsset.session_id == session.id,
                MediaAsset.organization_id == session.organization_id,
                MediaAsset.upload_status == "ready",
                MediaAsset.asset_type == "video",
            )
        )
        .scalars()
        .all()
    )
    added = 0
    if ffmpeg_bin and video_assets:
        storage = get_storage_backend()
        for asset in video_assets:
            with tempfile.TemporaryDirectory() as tmpdir:
                in_path = Path(tmpdir) / asset.original_filename
                in_path.write_bytes(storage.get_bytes(asset.storage_key))
                out_pattern = str(Path(tmpdir) / "frame_%04d.png")
                proc = subprocess.run(
                    [ffmpeg_bin, "-y", "-i", str(in_path), "-vf", "fps=0.5", out_pattern],
                    capture_output=True,
                    timeout=120,
                )
                if proc.returncode == 0:
                    for idx, frame_path in enumerate(sorted(Path(tmpdir).glob("frame_*.png"))):
                        data = frame_path.read_bytes()
                        phash = hashlib.sha256(data).hexdigest()[:16]
                        if phash in seen_hashes:
                            continue
                        seen_hashes.add(phash)
                        shot_id = uuid4()
                        key = build_storage_key(
                            organization_id=str(session.organization_id),
                            project_id=str(session.project_id),
                            session_id=str(session.id),
                            asset_type="keyframes",
                            asset_id=str(shot_id),
                            filename=frame_path.name,
                        )
                        storage.put_bytes(key, data, "image/png")
                        db.add(
                            Screenshot(
                                id=shot_id,
                                organization_id=session.organization_id,
                                session_id=session.id,
                                media_asset_id=asset.id,
                                storage_key=key,
                                captured_at=utcnow(),
                                relative_time_ms=idx * 2000,
                                perceptual_hash=phash,
                                is_keyframe=True,
                            )
                        )
                        added += 1
        db.commit()

    return {
        "existing_screenshots": len(existing_shots),
        "keyframes_extracted": added,
        "unique_hashes": len(seen_hashes),
    }
