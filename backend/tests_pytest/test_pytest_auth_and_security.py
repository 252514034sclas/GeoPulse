"""Pytest security, authentication, rate-limiting, CORS, header, and anti-IDOR suite."""
from __future__ import annotations

import os
import pytest
from fastapi.testclient import TestClient


@pytest.mark.security
def test_health_and_security_headers(client: TestClient) -> None:
    for path in ("/health", "/api/v1/health", "/api/v1/providers/health"):
        res = client.get(path)
        assert res.status_code == 200
        assert res.headers.get("X-Content-Type-Options") == "nosniff"
        assert res.headers.get("X-Frame-Options") == "DENY"
        assert res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
        assert "Permissions-Policy" in res.headers


@pytest.mark.security
def test_cors_blocks_arbitrary_untrusted_origin(client: TestClient) -> None:
    res = client.options(
        "/api/v1/health",
        headers={
            "Origin": "https://evil-attacker.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert res.headers.get("access-control-allow-origin") != "*"
    assert res.headers.get("access-control-allow-origin") != "https://evil-attacker.example.com"


@pytest.mark.security
def test_registration_validation_rejects_weak_and_invalid_inputs(client: TestClient) -> None:
    bad_payloads = [
        {"email": "not-an-email", "full_name": "Farmer A", "password": "StrongPass123!"},
        {"email": "a@example.com", "full_name": "X", "password": "StrongPass123!"},
        {"email": "weak@example.com", "full_name": "Farmer Weak", "password": "password"},
        {"email": "nonum@example.com", "full_name": "Farmer NoNum", "password": "OnlyLettersHere"},
        {"email": "short@example.com", "full_name": "Farmer Short", "password": "Abc12"},
    ]
    for payload in bad_payloads:
        res = client.post("/api/v1/auth/register", json=payload)
        assert res.status_code == 400


@pytest.mark.security
def test_auth_cache_control_login_logout_revocation_and_me(client: TestClient, farmer_factory) -> None:
    farmer = farmer_factory(full_name="Auth Token Farmer")
    headers = farmer["headers"]

    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.headers.get("Cache-Control") == "no-store"
    assert me.json()["email"] == farmer["email"]

    upd = client.put("/api/v1/auth/me", headers=headers, json={"farm_name": "Updated Delta Farm", "preferred_language": "ta"})
    assert upd.status_code == 200
    assert upd.json()["farm_name"] == "Updated Delta Farm"
    assert upd.json()["preferred_language"] == "ta"

    bad_login = client.post("/api/v1/auth/login", json={"email": farmer["email"], "password": "WrongPassword99!"})
    assert bad_login.status_code == 401
    assert bad_login.headers.get("Cache-Control") == "no-store"

    # Logout clears client session cleanly with statutory JWT expiration behavior.
    out = client.post("/api/v1/auth/logout", headers=headers)
    assert out.status_code == 200
    assert out.json()["server_jwt_revocation"] == "STATUTORY_EXPIRATION_ONLY"

    # Server-side token_version bump revokes previously issued JWTs immediately.
    import models
    from database import SessionLocal
    db = SessionLocal()
    try:
        u = db.query(models.UserModel).filter(models.UserModel.email == farmer["email"]).first()
        u.token_version = int(u.token_version or 1) + 1
        db.commit()
    finally:
        db.close()

    revoked_check = client.get("/api/v1/auth/me", headers=headers)
    assert revoked_check.status_code == 401


@pytest.mark.security
def test_forgot_and_reset_password_negative_paths(client: TestClient, farmer_factory) -> None:
    farmer = farmer_factory()
    fp = client.post("/api/v1/auth/forgot-password", json={"email": farmer["email"]})
    assert fp.status_code == 200
    data = fp.json()
    assert data.get("status") in {"DELIVERY_UNAVAILABLE", "EMAIL_SENT", "ACCEPTED"}

    bad_reset = client.post("/api/v1/auth/reset-password", json={"token": "invalid-reset-token-123", "new_password": "NewStrongPass2026!"})
    assert bad_reset.status_code == 400


@pytest.mark.security
def test_login_rate_limiter_enforces_429_and_ignores_spoofed_xff(client: TestClient, farmer_factory) -> None:
    farmer = farmer_factory()
    for i in range(10):
        res = client.post(
            "/api/v1/auth/login",
            json={"email": farmer["email"], "password": "WrongPassword99!"},
            headers={"X-Forwarded-For": f"10.0.0.{i + 1}"},
        )
        assert res.status_code == 401
    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": farmer["email"], "password": "WrongPassword99!"},
        headers={"X-Forwarded-For": "10.0.0.250"},
    )
    assert blocked.status_code == 429


@pytest.mark.security
def test_sqli_and_xss_payloads_never_crash_or_bypass_auth(client: TestClient, farmer_factory, agri_validation_stub) -> None:
    sqli = client.post("/api/v1/auth/login", json={"email": "' OR '1'='1", "password": "' OR 1=1 --"})
    assert sqli.status_code == 401

    farmer = farmer_factory()
    xss_name = "<script>alert('xss')</script> Paddy"
    created = client.post(
        "/api/v1/fields",
        headers=farmer["headers"],
        json={
            "name": xss_name,
            "crop_type": "Paddy (Rice)",
            "soil_type": "Loam",
            "area_acres": 2.0,
            "sowing_date": "2026-10-01",
            "latitude": 10.8155,
            "longitude": 79.1645,
            "boundary": "POLYGON ((79.1640 10.8150, 79.1650 10.8150, 79.1650 10.8160, 79.1640 10.8160, 79.1640 10.8150))",
        },
    )
    assert created.status_code == 200
    assert created.headers.get("Content-Type", "").startswith("application/json")
    assert created.headers.get("X-Content-Type-Options") == "nosniff"
    # Verify query endpoints safely parameterize SQLi strings.
    mandi = client.get("/api/v1/mandi/rates/' OR '1'='1")
    assert mandi.status_code == 200


@pytest.mark.security
def test_cross_tenant_idor_and_adapter_privacy_enforced(client: TestClient, farmer_factory, agri_validation_stub) -> None:
    farmer_a = farmer_factory(full_name="Farmer A")
    farmer_b = farmer_factory(full_name="Farmer B")

    field_res = client.post(
        "/api/v1/fields",
        headers=farmer_a["headers"],
        json={
            "name": "Alpha Secret Field",
            "crop_type": "Paddy (Rice)",
            "soil_type": "Loam",
            "area_acres": 3.0,
            "sowing_date": "2026-10-01",
            "latitude": 10.8155,
            "longitude": 79.1645,
            "boundary": "POLYGON ((79.1640 10.8150, 79.1650 10.8150, 79.1650 10.8160, 79.1640 10.8160, 79.1640 10.8150))",
        },
    )
    assert field_res.status_code == 200
    fid = field_res.json()["id"]

    task_res = client.post(
        "/api/v1/advisory/tasks",
        headers=farmer_a["headers"],
        json={"field_id": fid, "task_type": "Irrigation", "title": "Irrigate Plot", "description": "Morning watering"},
    )
    assert task_res.status_code == 200
    tid = task_res.json()["id"]

    # Farmer B must get 403 across all direct field and task endpoints.
    forbidden_gets = [
        f"/api/v1/fields/{fid}",
        f"/api/v1/satellite/health/{fid}",
        f"/api/v1/satellite/moisture/{fid}",
        f"/api/v1/satellite/history/{fid}",
        f"/api/v1/satellite/multi-source/{fid}",
        f"/api/v1/fields/{fid}/irrigation",
        f"/api/v1/fields/{fid}/sowing-recommendation",
        f"/api/v1/fields/{fid}/observations",
        f"/api/v1/intelligence/field-status/{fid}",
        f"/api/v1/intelligence/unified/{fid}",
        f"/api/v1/intelligence/yield-estimate/{fid}",
        f"/api/v1/intelligence/disease-risk/{fid}",
    ]
    for endpoint in forbidden_gets:
        r = client.get(endpoint, headers=farmer_b["headers"])
        assert r.status_code == 403, f"Expected 403 on {endpoint}, got {r.status_code}"

    assert client.put(f"/api/v1/fields/{fid}", headers=farmer_b["headers"], json={"name": "Hijacked"}).status_code == 403
    assert client.delete(f"/api/v1/fields/{fid}", headers=farmer_b["headers"]).status_code == 403
    assert client.post(f"/api/v1/advisory/tasks/{tid}/complete", headers=farmer_b["headers"]).status_code == 403

    # Unauthenticated adapters must NEVER leak Farmer A's parcel coordinates when lat/lon omitted.
    isro_anon = client.get("/api/v1/adapters/isro")
    assert isro_anon.status_code == 200
    sar = isro_anon.json().get("eos04_sar_sample", {})
    assert abs(float(sar.get("latitude", 0.0)) - 10.8155) > 0.5

    # Internal scheduler endpoints fail closed without internal/admin header.
    assert client.get("/api/v1/notifications/scheduler/status").status_code == 403
    assert client.post("/api/v1/notifications/scheduler/trigger").status_code == 403
    assert client.get(
        "/api/v1/notifications/scheduler/status",
        headers={"X-Internal-Token": os.environ["INTERNAL_API_TOKEN"]},
    ).status_code == 200
