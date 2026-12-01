import hashlib
import io
import json
import zipfile
from uuid import uuid4


def test_multi_format_exports_session_bundle_and_client_downloads(client):
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "dl_user@example.com",
            "password": "StrongPassword!123",
            "full_name": "Download Tester",
            "organization_name": "Downloads Org",
        },
    ).json()
    token = reg["access_token"]
    org_id = reg["user"]["memberships"][0]["organization_id"]
    headers = {"Authorization": f"Bearer {token}", "X-Organization-Id": org_id}

    proj = client.post("/api/v1/projects", headers=headers, json={"name": "Download App"}).json()
    env_id = proj["environments"][0]["id"]
    sess = client.post(
        "/api/v1/sessions",
        headers=headers,
        json={
            "project_id": proj["id"],
            "environment_id": env_id,
            "title": "Checkout Download Flow",
            "consent_confirmed": True,
        },
    ).json()
    session_id = sess["id"]

    src = client.post(
        f"/api/v1/sessions/{session_id}/sources",
        headers=headers,
        json={"platform": "web", "source_name": "Chrome"},
    ).json()
    source_id = src["id"]

    # Upload media asset & verify signed download URL via /sessions/{id}/assets
    media_bytes = b"SAMPLE_WEBM_DATA_FOR_DOWNLOAD"
    init = client.post(
        "/api/v1/uploads/initiate",
        headers=headers,
        json={
            "session_id": session_id,
            "source_id": source_id,
            "asset_type": "video",
            "filename": "demo.webm",
            "mime_type": "video/webm",
            "file_size_bytes": len(media_bytes),
            "sha256_checksum": hashlib.sha256(media_bytes).hexdigest(),
        },
    ).json()
    assert client.put(init["upload_url"], content=media_bytes).status_code == 200
    assert client.post(f"/api/v1/uploads/{init['asset_id']}/complete", headers=headers, json={}).status_code == 200

    assets = client.get(f"/api/v1/sessions/{session_id}/assets", headers=headers)
    assert assets.status_code == 200
    assert len(assets.json()) == 1
    dl_media = client.get(assets.json()[0]["download_url"])
    assert dl_media.status_code == 200
    assert dl_media.content == media_bytes

    # Ingest event, screenshot & transcript, then process
    client.post(
        f"/api/v1/sessions/{session_id}/events/batch",
        headers=headers,
        json={
            "events": [
                {
                    "event_id": str(uuid4()),
                    "session_id": session_id,
                    "source_id": source_id,
                    "platform": "web",
                    "event_type": "click",
                    "sequence_number": 1,
                    "occurred_at": "2026-12-01T10:00:01Z",
                    "relative_time_ms": 500,
                    "page_title": "Checkout",
                    "element": {"label": "Pay Now", "role": "button", "accessible_name": "Pay Now"},
                    "action": {"type": "click", "description": "Clicked Pay Now"},
                    "redaction": {"applied": True, "rules": []},
                    "payload": {},
                }
            ]
        },
    )
    client.post(
        f"/api/v1/sessions/{session_id}/screenshots",
        headers=headers,
        json={"source_id": source_id, "relative_time_ms": 500, "filename": "pay.png"},
    )
    client.post(
        "/api/v1/meetings/upload",
        headers=headers,
        json={"session_id": session_id, "format": "txt", "content": "BA: Click Pay Now to submit order."},
    )

    # Download session ZIP bundle
    bundle_resp = client.get(f"/api/v1/sessions/{session_id}/bundle", headers=headers)
    assert bundle_resp.status_code == 200
    assert bundle_resp.headers["content-type"] == "application/zip"
    with zipfile.ZipFile(io.BytesIO(bundle_resp.content)) as zf:
        names = set(zf.namelist())
        assert "session.json" in names
        assert "events.json" in names
        assert "transcript.txt" in names
        assert any(n.startswith("screenshots/") for n in names)

    # Process session & export JSON, CSV, and Markdown
    proc = client.post(f"/api/v1/sessions/{session_id}/process", headers=headers)
    assert proc.status_code == 202
    wf = client.get("/api/v1/workflows", headers=headers).json()[0]
    ver_id = wf["current_version_id"]

    for fmt, expected_mime in [
        ("json", "application/json"),
        ("csv", "text/csv"),
        ("markdown", "text/markdown"),
    ]:
        exp = client.post(f"/api/v1/versions/{ver_id}/exports", headers=headers, json={"format": fmt})
        assert exp.status_code == 202
        exp_data = exp.json()
        assert exp_data["status"] == "completed"
        dl = client.get(f"/api/v1/exports/{exp_data['id']}/download", headers=headers)
        assert dl.status_code == 200
        assert expected_mime in dl.headers["content-type"]
        if fmt == "json":
            parsed = json.loads(dl.content.decode("utf-8"))
            assert parsed["journey_name"] == "Checkout Download Flow"
        elif fmt == "csv":
            assert "Sequence,Step Key,Node Type" in dl.text
        else:
            assert "# Checkout Download Flow" in dl.text

    # Download built Chrome extension ZIP
    ext_dl = client.get("/api/v1/clients/browser-extension/download", headers={"Authorization": f"Bearer {token}"})
    assert ext_dl.status_code == 200
    assert ext_dl.headers["content-type"] == "application/zip"
    with zipfile.ZipFile(io.BytesIO(ext_dl.content)) as zf:
        assert "manifest.json" in zf.namelist()
        manifest = json.loads(zf.read("manifest.json"))
        assert manifest["action"]["default_popup"] == "dist/popup.html"

    # Extension-context endpoint resolves org from session_id alone & isolates cross-org users
    ctx_ok = client.get(f"/api/v1/sessions/{session_id}/extension-context", headers={"Authorization": f"Bearer {token}"})
    assert ctx_ok.status_code == 200
    assert ctx_ok.json()["organization_id"] == org_id

    other = client.post(
        "/api/v1/auth/register",
        json={
            "email": "other_org@example.com",
            "password": "StrongPassword!123",
            "full_name": "Other User",
            "organization_name": "Other Org",
        },
    ).json()
    ctx_forbidden = client.get(
        f"/api/v1/sessions/{session_id}/extension-context",
        headers={"Authorization": f"Bearer {other['access_token']}"},
    )
    assert ctx_forbidden.status_code == 403
