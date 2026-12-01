import shutil
import subprocess
import tempfile
from pathlib import Path

from app.models.capture import (
    CaptureEvent,
    CaptureSession,
    Screenshot,
    VisualAnalysisResult,
)
from app.modules.uploads.storage import get_storage_backend
from sqlalchemy import select
from sqlalchemy.orm import Session

from services.worker.prompts import PROMPT_VERSIONS
from services.worker.providers.factory import get_ai_provider


def run_ocr(db: Session, session: CaptureSession) -> dict:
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
    tesseract_bin = shutil.which("tesseract")
    storage = get_storage_backend()
    processed = 0
    for shot in shots:
        if shot.ocr_text:
            continue
        if tesseract_bin and storage.exists(shot.storage_key):
            with tempfile.TemporaryDirectory() as tmpdir:
                img_path = Path(tmpdir) / "shot.png"
                img_path.write_bytes(storage.get_bytes(shot.storage_key))
                proc = subprocess.run(
                    [tesseract_bin, str(img_path), "stdout"],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                if proc.returncode == 0 and proc.stdout.strip():
                    shot.ocr_text = proc.stdout.strip()[:4000]
                    processed += 1
                    continue
        shot.ocr_text = shot.ocr_text or ""
    db.commit()
    return {"tesseract_available": bool(tesseract_bin), "screenshots_total": len(shots), "ocr_extracted": processed}


def run_visual_analysis(db: Session, session: CaptureSession) -> dict:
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
    provider = get_ai_provider()
    analyzed = 0
    for shot in shots:
        existing = db.execute(
            select(VisualAnalysisResult).where(VisualAnalysisResult.screenshot_id == shot.id)
        ).scalar_one_or_none()
        if existing:
            continue

        nearest_event = min(
            events,
            key=lambda e: abs(e.relative_time_ms - shot.relative_time_ms),
            default=None,
        )
        page_title = nearest_event.page_title if nearest_event else None
        page_url = nearest_event.page_url if nearest_event else None
        out = provider.analyze_screen(shot.ocr_text or "", page_title, page_url)
        db.add(
            VisualAnalysisResult(
                organization_id=session.organization_id,
                session_id=session.id,
                screenshot_id=shot.id,
                provider=provider.name,
                model_name=provider.model_name,
                prompt_version=PROMPT_VERSIONS["screen_analyzer"],
                detected_screen_name=out.detected_screen_name,
                ui_elements=out.ui_elements,
                summary_text=out.summary_text,
                confidence=out.confidence,
            )
        )
        analyzed += 1
    db.commit()
    return {"provider": provider.name, "screenshots_analyzed": analyzed}
