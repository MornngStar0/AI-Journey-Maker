import sys
from pathlib import Path
from uuid import uuid4

REPO_ROOT = Path(__file__).resolve().parents[3]
API_DIR = REPO_ROOT / "services" / "api"
for p in (str(REPO_ROOT), str(API_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.core.database import utcnow
from app.models import Base
from app.models.capture import (
    ApplicationEnvironment,
    CaptureEvent,
    CaptureSession,
    CaptureSource,
    ProcessingJob,
    Project,
)
from app.models.identity import Organization, User
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from services.worker.pipelines import orchestrator


def test_pipeline_resumes_from_failed_stage_without_rerunning_completed(tmp_path, monkeypatch):
    eng = create_engine(f"sqlite:///{(tmp_path / 'resume.db').as_posix()}")
    Base.metadata.create_all(eng)
    Session = sessionmaker(bind=eng)

    with Session() as db:
        user = User(email="resume@example.com", password_hash="x", full_name="Resume")
        org = Organization(name="Resume Org", slug="resume-org")
        db.add_all([user, org])
        db.flush()
        proj = Project(organization_id=org.id, name="Resume App", slug="resume-app", created_by=user.id)
        db.add(proj)
        db.flush()
        env = ApplicationEnvironment(organization_id=org.id, project_id=proj.id, name="QA")
        db.add(env)
        db.flush()
        sess = CaptureSession(
            organization_id=org.id,
            project_id=proj.id,
            environment_id=env.id,
            title="Resume Session",
            consent_confirmed=True,
            created_by=user.id,
        )
        db.add(sess)
        db.flush()
        src = CaptureSource(organization_id=org.id, session_id=sess.id, platform="web", source_name="Chrome")
        db.add(src)
        db.flush()
        db.add(
            CaptureEvent(
                organization_id=org.id,
                session_id=sess.id,
                source_id=src.id,
                event_id=uuid4(),
                platform="web",
                event_type="click",
                sequence_number=1,
                occurred_at=utcnow(),
                relative_time_ms=500,
                action_json={"type": "click", "description": "Clicked Save"},
                redaction_json={"applied": True, "rules": []},
                payload_json={},
            )
        )
        job = ProcessingJob(
            organization_id=org.id,
            session_id=sess.id,
            status="queued",
            stage_states={},
            correlation_id="corr-1",
        )
        db.add(job)
        db.commit()

        call_counts = {"upload_validation": 0, "ocr": 0}
        orig_stages = list(orchestrator.PIPELINE_STAGES)

        def wrap_upload(session_db, cap_sess):
            call_counts["upload_validation"] += 1
            return {"ok": True}

        def failing_ocr(session_db, cap_sess):
            call_counts["ocr"] += 1
            if call_counts["ocr"] == 1:
                raise RuntimeError("Transient OCR timeout")
            return {"recovered": True}

        patched = [
            (name, wrap_upload if name == "upload_validation" else fn)
            for name, fn in orig_stages
        ]
        patched = [
            (name, failing_ocr if name == "ocr" else fn)
            for name, fn in patched
        ]
        monkeypatch.setattr(orchestrator, "PIPELINE_STAGES", patched)

        # First run fails at OCR after completing upstream stages
        res1 = orchestrator.execute_processing_job(db, job.id)
        assert res1.status == "failed"
        assert res1.stage_states["upload_validation"]["status"] == "completed"
        assert res1.stage_states["ocr"]["status"] == "failed"
        assert call_counts["upload_validation"] == 1

        # Retry skips already-completed upload_validation and succeeds on OCR
        res2 = orchestrator.execute_processing_job(db, job.id)
        assert res2.status == "completed"
        assert res2.stage_states["ocr"]["status"] == "completed"
        assert call_counts["upload_validation"] == 1
        assert call_counts["ocr"] == 2
