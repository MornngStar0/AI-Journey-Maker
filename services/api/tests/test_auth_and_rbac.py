def register_and_login(client, email: str, full_name: str, org_name: str | None = None):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword!123",
            "full_name": full_name,
            "organization_name": org_name,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_auth_lifecycle_and_refresh_rotation(client):
    reg = register_and_login(client, "owner1@example.com", "Owner One", "Acme QA Corp")
    access1 = reg["access_token"]
    refresh1 = reg["refresh_token"]

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access1}"})
    assert me.status_code == 200
    assert me.json()["email"] == "owner1@example.com"
    assert len(me.json()["memberships"]) == 1
    assert me.json()["memberships"][0]["role"] == "owner"

    # Refresh token rotates cleanly
    ref = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh1})
    assert ref.status_code == 200
    refresh2 = ref.json()["refresh_token"]
    assert refresh2 != refresh1

    # Reusing already-rotated refresh1 must fail and revoke token family
    reused = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh1})
    assert reused.status_code == 401

    revoked_next = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh2})
    assert revoked_next.status_code == 401

    # Login again with password
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "owner1@example.com", "password": "StrongPassword!123"},
    )
    assert login.status_code == 200
    refresh3 = login.json()["refresh_token"]

    # Logout revokes session
    out = client.post("/api/v1/auth/logout", json={"refresh_token": refresh3})
    assert out.status_code == 200
    after_logout = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh3})
    assert after_logout.status_code == 401


def test_rbac_enforcement_across_roles(client):
    owner_data = register_and_login(client, "owner2@example.com", "Owner Two", "RBAC Org")
    owner_token = owner_data["access_token"]
    org_id = owner_data["user"]["memberships"][0]["organization_id"]

    # Invite a Tester and a Viewer
    inv_tester = client.post(
        f"/api/v1/organizations/{org_id}/invitations",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"email": "tester1@example.com", "role": "tester"},
    )
    assert inv_tester.status_code == 201
    tester_inv_token = inv_tester.json()["invitation_token"]

    tester_reg = register_and_login(client, "tester1@example.com", "QA Tester")
    tester_token = tester_reg["access_token"]
    acc = client.post(
        "/api/v1/invitations/accept",
        headers={"Authorization": f"Bearer {tester_token}"},
        json={"token": tester_inv_token},
    )
    assert acc.status_code == 200
    assert acc.json()["role"] == "tester"

    # Tester CANNOT create projects or view audit logs
    proj_denied = client.post(
        "/api/v1/projects",
        headers={"Authorization": f"Bearer {tester_token}", "X-Organization-Id": org_id},
        json={"name": "Unauthorized Project"},
    )
    assert proj_denied.status_code == 403

    audit_denied = client.get(
        "/api/v1/audit-logs",
        headers={"Authorization": f"Bearer {tester_token}", "X-Organization-Id": org_id},
    )
    assert audit_denied.status_code == 403

    # Owner CAN create project and view audit logs
    proj_ok = client.post(
        "/api/v1/projects",
        headers={"Authorization": f"Bearer {owner_token}", "X-Organization-Id": org_id},
        json={"name": "Authorized Project"},
    )
    assert proj_ok.status_code == 201
    audit_ok = client.get(
        "/api/v1/audit-logs",
        headers={"Authorization": f"Bearer {owner_token}", "X-Organization-Id": org_id},
    )
    assert audit_ok.status_code == 200
    assert audit_ok.json()["total"] >= 1
