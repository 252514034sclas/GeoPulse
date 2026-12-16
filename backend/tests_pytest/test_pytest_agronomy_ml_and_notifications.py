"""Pytest agronomy, ML inference governance, intelligence endpoints, budget, market, and FCM suite."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


@pytest.mark.integration
def test_ml_registry_and_fallback_matrix_endpoints(client: TestClient) -> None:
    reg = client.get("/api/v1/ml/registry")
    assert reg.status_code == 200
    reg_json = reg.json()
    assert isinstance(reg_json, dict)
    assert reg_json["total_registered_entries"] >= 17
    assert reg_json["approved_production_count"] >= 6

    fb = client.get("/api/v1/intelligence/fallback-matrix")
    assert fb.status_code == 200
    fb_json = fb.json()
    assert fb_json["total_engines"] >= 18
    assert fb_json["ml_registry_entries_covered"] >= 17


@pytest.mark.integration
def test_agronomy_weather_sowing_fertilizer_and_budget_validation(client: TestClient, farmer_factory, agri_validation_stub) -> None:
    farmer = farmer_factory()
    headers = farmer["headers"]
    created = client.post(
        "/api/v1/fields",
        headers=headers,
        json={
            "name": "Cauvery Samba Block",
            "crop_type": "Paddy (Rice)",
            "soil_type": "Loam",
            "area_acres": 2.5,
            "sowing_date": "2026-10-01",
            "latitude": 10.8155,
            "longitude": 79.1645,
            "boundary": "POLYGON ((79.1640 10.8150, 79.1650 10.8150, 79.1650 10.8160, 79.1640 10.8160, 79.1640 10.8150))",
        },
    )
    fid = created.json()["id"]

    # Weather, spray window, irrigation, sowing
    assert client.get("/api/v1/weather/current", headers=headers, params={"field_id": fid}).status_code == 200
    assert client.get("/api/v1/weather/spray-window", headers=headers, params={"field_id": fid}).status_code == 200
    assert client.get("/api/v1/weather/history", headers=headers, params={"lat": 10.8155, "lon": 79.1645}).status_code == 200
    assert client.get(f"/api/v1/fields/{fid}/irrigation", headers=headers).status_code == 200
    assert client.get(f"/api/v1/fields/{fid}/sowing-recommendation", headers=headers).status_code == 200

    # Fertilizer calculation & zero-area safety lock
    fert = client.post(
        "/api/v1/fertilizer/calculate",
        headers=headers,
        json={"crop_type": "Paddy (Rice)", "area_acres": 2.5, "field_id": fid},
    )
    assert fert.status_code == 200
    assert fert.json()["urea_total_kg"] > 0

    zero_fert = client.post(
        "/api/v1/fertilizer/calculate",
        headers=headers,
        json={"crop_type": "Paddy (Rice)", "area_acres": 0.0},
    )
    assert zero_fert.status_code == 200
    assert zero_fert.json()["urea_total_kg"] == 0.0

    # Negative/zero budget expense must fail validation (defect fix check)
    bad_exp = client.post(
        "/api/v1/budget/expenses",
        headers=headers,
        json={"field_id": fid, "category": "Fertilizer", "amount": -500.0},
    )
    assert bad_exp.status_code == 422

    good_exp = client.post(
        "/api/v1/budget/expenses",
        headers=headers,
        json={"field_id": fid, "category": "Seeds", "amount": 1800.0, "notes": "BPT 5204 seeds"},
    )
    assert good_exp.status_code == 200
    assert client.get("/api/v1/budget/summary", headers=headers).json()["total_expenses"] == pytest.approx(1800.0)


@pytest.mark.integration
def test_all_intelligence_endpoints_yield_market_disease_and_agronomist(client: TestClient, farmer_factory, agri_validation_stub) -> None:
    farmer = farmer_factory()
    headers = farmer["headers"]
    created = client.post(
        "/api/v1/fields",
        headers=headers,
        json={
            "name": "Intelligence Test Field",
            "crop_type": "Paddy (Rice)",
            "soil_type": "Clay Loam",
            "area_acres": 3.0,
            "sowing_date": "2026-10-05",
            "latitude": 10.8155,
            "longitude": 79.1645,
            "boundary": "POLYGON ((79.1640 10.8150, 79.1650 10.8150, 79.1650 10.8160, 79.1640 10.8160, 79.1640 10.8150))",
        },
    )
    fid = created.json()["id"]

    # Missing coordinates and field_id must return clean 400 validation error
    assert client.get("/api/v1/intelligence/spraying-suitability", headers=headers).status_code == 400

    for route in (
        f"/api/v1/intelligence/field-status/{fid}",
        f"/api/v1/intelligence/irrigation-prediction/{fid}",
        f"/api/v1/intelligence/water-stress-risk/{fid}",
        f"/api/v1/intelligence/crop-growth/{fid}",
        f"/api/v1/intelligence/spraying-suitability?field_id={fid}",
        f"/api/v1/intelligence/vegetation-trend/{fid}",
        f"/api/v1/intelligence/unified/{fid}",
        f"/api/v1/intelligence/yield-estimate/{fid}",
        "/api/v1/intelligence/market-guidance?commodity=Paddy",
        "/api/v1/intelligence/crop-recommendation?lat=10.8155&lon=79.1645",
        "/api/v1/intelligence/weather-risks?lat=10.8155&lon=79.1645",
    ):
        r = client.get(route, headers=headers)
        assert r.status_code == 200, f"{route} returned {r.status_code}: {r.text}"

    # Disease risk endpoint must strictly mark unconfirmed screening and disable photo diagnosis
    dis = client.get(f"/api/v1/intelligence/disease-risk/{fid}", headers=headers)
    assert dis.status_code == 200
    djson = dis.json()
    assert djson["diagnosis_confirmed"] is False
    assert djson["confirmed_diagnosis"] is None
    assert djson["image_classification"]["enabled"] is False

    ask = client.post(
        "/api/v1/intelligence/agronomist-ask",
        headers=headers,
        json={"field_id": fid, "question": "Should I irrigate today?", "language": "en"},
    )
    assert ask.status_code == 200

    # Market & TNAU knowledge routes
    assert client.get("/api/v1/mandi/prices", params={"commodity": "Cotton", "state": "Tamil Nadu"}).status_code == 200
    assert client.get("/api/v1/knowledge/crop-advisory", params={"crop": "Paddy"}).status_code == 200


@pytest.mark.integration
def test_notifications_fcm_registration_logout_preservation_and_preferences(client: TestClient, farmer_factory, agri_validation_stub) -> None:
    farmer = farmer_factory()
    headers = farmer["headers"]
    client.post(
        "/api/v1/fields",
        headers=headers,
        json={
            "name": "Alert Field",
            "crop_type": "Paddy (Rice)",
            "soil_type": "Loam",
            "area_acres": 2.0,
            "sowing_date": "2026-10-05",
            "latitude": 10.8155,
            "longitude": 79.1645,
        },
    )

    # Invalid short token rejected
    bad_tok = client.post("/api/v1/notifications/devices/register", headers=headers, json={"fcm_token": "short"})
    assert bad_tok.status_code == 422

    tok = "fcm_valid_qa_token_" + "x" * 32
    reg = client.post(
        "/api/v1/notifications/devices/register",
        headers=headers,
        json={"fcm_token": tok, "device_type": "android", "device_name": "Pixel QA"},
    )
    assert reg.status_code == 200
    assert reg.json()["is_active"] is True

    eval_res = client.post("/api/v1/notifications/evaluate?bypass_quiet_hours=true", headers=headers)
    assert eval_res.status_code == 200

    history = client.get("/api/v1/notifications", headers=headers)
    assert history.status_code == 200
    items = history.json()
    if items:
        nid = items[0]["id"]
        assert client.post(f"/api/v1/notifications/{nid}/read", headers=headers).status_code == 200

    # Unregister suppresses push without deleting user's stored history
    unreg = client.post("/api/v1/notifications/devices/unregister", headers=headers, json={"fcm_token": tok})
    assert unreg.status_code == 200
    assert unreg.json()["status"] == "deactivated"

    history_after = client.get("/api/v1/notifications", headers=headers)
    assert history_after.status_code == 200
    assert len(history_after.json()) == len(items)
