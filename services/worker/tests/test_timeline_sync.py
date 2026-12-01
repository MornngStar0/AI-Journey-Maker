import sys
from pathlib import Path
from uuid import uuid4

REPO_ROOT = Path(__file__).resolve().parents[3]
API_DIR = REPO_ROOT / "services" / "api"
for p in (str(REPO_ROOT), str(API_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.core.database import utcnow
from app.models.capture import (
    ApplicationEnvironment,
    CaptureEvent,
    CaptureSession,
    CaptureSource,
    Project,
)
from app.models.identity import Organization, User

from services.worker.pipelines.sync_stage import run_timeline_synchronization


def test_timeline_synchronization_clock_offset(tmp_path):
    from app.models import Base
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    eng = create_engine(f"sqlite:///{(tmp_path / 'sync.db').as_posix()}")
    Base.metadata.create_all(eng)
    Session = sessionmaker(bind=eng)
    with Session() as db:
        user = User(email="sync@example.com", password_hash="x", full_name="Sync")
        org = Organization(name="Sync Org", slug="sync-org")
        db.add_all([user, org])
        db.flush()
        proj = Project(organization_id=org.id, name="Sync App", slug="sync-app", created_by=user.id)
        db.add(proj)
        db.flush()
        env = ApplicationEnvironment(organization_id=org.id, project_id=proj.id, name="QA")
        db.add(env)
        db.flush()
        sess = CaptureSession(
            organization_id=org.id,
            project_id=proj.id,
            environment_id=env.id,
            title="Sync Session",
            consent_confirmed=True,
            created_by=user.id,
        )
        db.add(sess)
        db.flush()
        src = CaptureSource(
            organization_id=org.id,
            session_id=sess.id,
            platform="web",
            source_name="Chrome",
            clock_offset_ms=2500,
        )
        db.add(src)
        db.flush()
        ev = CaptureEvent(
            organization_id=org.id,
            session_id=sess.id,
            source_id=src.id,
            event_id=uuid4(),
            platform="web",
            event_type="click",
            sequence_number=1,
            occurred_at=utcnow(),
            relative_time_ms=1000,
            action_json={"type": "click", "description": "Clicked Save"},
            redaction_json={"applied": True, "rules": []},
            payload_json={},
        )
        db.add(ev)
        db.commit()

        summary = run_timeline_synchronization(db, sess)
        assert summary["events_normalized"] == 1
        db.refresh(ev)
        # session_time = source_time + source_offset => 1000 + 2500 = 3500
        assert ev.relative_time_ms == 1000
        assert ev.normalized_time_ms == 3500
