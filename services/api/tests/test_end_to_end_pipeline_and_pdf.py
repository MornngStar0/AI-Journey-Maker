import hashlib
from uuid import uuid4


def test_complete_journey_capture_process_approve_and_pdf_export(client):
    # 1. Register & create org
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "ba_lead@example.com",
            "password": "StrongPassword!123",
            "full_name": "Priya BA",
            "organization_name": "Journey Demo Org",
        },
    ).json()
    token = reg["access_token"]
    org_id = reg["user"]["memberships"][0]["organization_id"]
    headers = {"Authorization": f"Bearer {token}", "X-Organization-Id": org_id}

    # 2. Create project & use default QA environment
    proj = client.post("/api/v1/projects", headers=headers, json={"name": "HR Portal"}).json()
    env_id = proj["environments"][0]["id"]

    # 3. Create capture session
    sess = client.post(
        "/api/v1/sessions",
        headers=headers,
        json={
            "project_id": proj["id"],
            "environment_id": env_id,
            "title": "Employee Registration Flow",
            "consent_confirmed": True,
            "recording_notice_shown": True,
        },
    ).json()
    session_id = sess["id"]

    # 4. Register web capture source
    src = client.post(
        f"/api/v1/sessions/{session_id}/sources",
        headers=headers,
        json={"platform": "web", "source_name": "Chrome Extension", "clock_offset_ms": 0},
    ).json()
    source_id = src["id"]

    # 5. Initiate & complete valid recording upload
    media_bytes = b"WEBM_TEST_RECORDING_FIXTURE_BYTES"
    init = client.post(
        "/api/v1/uploads/initiate",
        headers=headers,
        json={
            "session_id": session_id,
            "source_id": source_id,
            "asset_type": "video",
            "filename": "kt-demo.webm",
            "mime_type": "video/webm",
            "file_size_bytes": len(media_bytes),
            "sha256_checksum": hashlib.sha256(media_bytes).hexdigest(),
        },
    )
    assert init.status_code == 201
    asset_id = init.json()["asset_id"]
    assert client.put(init.json()["upload_url"], content=media_bytes).status_code == 200
    assert client.post(f"/api/v1/uploads/{asset_id}/complete", headers=headers, json={}).status_code == 200

    # 6. Upload VTT transcript
    vtt = """WEBVTT

00:00:00.500 --> 00:00:04.500
Priya BA: Open Employee Management and click Add Employee.

00:00:11.000 --> 00:00:15.500
Priya BA: The Employee ID must be unique before submitting the form.
"""
    tr = client.post(
        "/api/v1/meetings/upload",
        headers=headers,
        json={"session_id": session_id, "media_asset_id": asset_id, "format": "vtt", "content": vtt},
    )
    assert tr.status_code == 201
    assert tr.json()["segments_created"] == 2

    # 7. Upload screenshot & ingest Capture Protocol events (including duplicate idempotency check)
    shot = client.post(
        f"/api/v1/sessions/{session_id}/screenshots",
        headers=headers,
        json={
            "source_id": source_id,
            "relative_time_ms": 1200,
            "ocr_text": "Employee Management\nAdd Employee",
            "filename": "step1.png",
        },
    )
    assert shot.status_code == 201

    ev1_id = str(uuid4())
    ev2_id = str(uuid4())
    batch_payload = {
        "events": [
            {
                "event_id": ev1_id,
                "session_id": session_id,
                "source_id": source_id,
                "platform": "web",
                "event_type": "click",
                "sequence_number": 1,
                "occurred_at": "2026-12-01T10:00:01Z",
                "relative_time_ms": 1200,
                "page_url": "https://qa.hr.local/employees",
                "page_title": "Employee Management",
                "element": {"label": "Add Employee", "role": "button", "accessible_name": "Add Employee"},
                "action": {"type": "click", "description": "Clicked Add Employee button"},
                "redaction": {"applied": True, "rules": ["password_mask"]},
                "payload": {},
            },
            {
                "event_id": ev2_id,
                "session_id": session_id,
                "source_id": source_id,
                "platform": "web",
                "event_type": "form_submit",
                "sequence_number": 2,
                "occurred_at": "2026-12-01T10:00:12Z",
                "relative_time_ms": 12000,
                "page_url": "https://qa.hr.local/employees/new",
                "page_title": "New Employee Form",
                "element": {"label": "Save Employee", "role": "button", "accessible_name": "Save Employee"},
                "action": {"type": "form_submit", "description": "Submitted New Employee form"},
                "redaction": {"applied": True, "rules": ["password_mask"]},
                "payload": {},
            },
        ]
    }
    b1 = client.post(f"/api/v1/sessions/{session_id}/events/batch", headers=headers, json=batch_payload)
    assert b1.status_code == 200
    assert b1.json()["accepted"] == 2
    # Idempotent retry
    b2 = client.post(f"/api/v1/sessions/{session_id}/events/batch", headers=headers, json=batch_payload)
    assert b2.status_code == 200
    assert b2.json()["accepted"] == 0
    assert b2.json()["duplicates_ignored"] == 2

    # 8. Trigger processing pipeline (runs synchronously in test fixture via CELERY_TASK_ALWAYS_EAGER=true)
    proc = client.post(f"/api/v1/sessions/{session_id}/process", headers=headers)
    assert proc.status_code == 202
    job_data = proc.json()
    assert job_data["status"] == "completed"
    assert job_data["stage_states"]["ai_workflow_extraction"]["status"] == "completed"

    # 9. Retrieve generated workflow & version
    wfs = client.get("/api/v1/workflows", headers=headers).json()
    assert len(wfs) >= 1
    wf = wfs[0]
    ver_id = wf["current_version_id"]
    ver = client.get(f"/api/v1/versions/{ver_id}", headers=headers).json()
    assert len(ver["steps"]) >= 4
    assert ver["validation_report"]["evidence_coverage"] > 0

    # Verify observed_result != auto-copied expected_result on step without explicit expectation
    click_step = next(s for s in ver["steps"] if "Add Employee" in s["title"])
    assert click_step["observed_result"] is not None
    assert click_step["expected_result"] is None
    assert len(click_step["evidence_links"]) >= 1

    # 10. Edit step, submit review, approve immutable version
    edit_step = client.patch(
        f"/api/v1/versions/{ver_id}/steps/{click_step['id']}",
        headers=headers,
        json={"expected_result": "New Employee creation drawer opens"},
    )
    assert edit_step.status_code == 200
    assert edit_step.json()["expected_result"] == "New Employee creation drawer opens"

    assert client.post(f"/api/v1/versions/{ver_id}/submit-review", headers=headers, json={"notes": "Ready"}).status_code == 200
    app_resp = client.post(f"/api/v1/versions/{ver_id}/approve", headers=headers, json={"notes": "LGTM"})
    assert app_resp.status_code == 200
    assert app_resp.json()["is_immutable"] is True
    assert app_resp.json()["status"] == "approved"

    # Approved version cannot be edited directly (409 Conflict)
    locked = client.patch(
        f"/api/v1/versions/{ver_id}/steps/{click_step['id']}",
        headers=headers,
        json={"title": "Should Fail"},
    )
    assert locked.status_code == 409

    # Forking approved version creates mutable v2 draft
    forked = client.post(f"/api/v1/workflows/{wf['id']}/versions", headers=headers)
    assert forked.status_code == 201
    assert forked.json()["version_number"] == 2
    assert forked.json()["is_immutable"] is False

    # 11. Full-text search finds workflow & transcript
    srch = client.get("/api/v1/search?q=Employee", headers=headers)
    assert srch.status_code == 200
    assert len(srch.json()["workflows"]) >= 1
    assert len(srch.json()["transcripts"]) >= 1

    # 12. Real Playwright PDF export
    exp = client.post(f"/api/v1/versions/{ver_id}/exports", headers=headers, json={"format": "pdf"})
    assert exp.status_code == 202
    exp_data = exp.json()
    assert exp_data["status"] == "completed", exp_data.get("error_message")
    dl = client.get(f"/api/v1/exports/{exp_data['id']}/download", headers=headers)
    assert dl.status_code == 200
    assert dl.headers["content-type"] == "application/pdf"
    assert dl.content[:5] == b"%PDF-"
