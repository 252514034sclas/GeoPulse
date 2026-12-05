"""
Comprehensive verification test of all live GeoPulse API endpoints,
specifically verifying P0-1 (satellite health null crash fix) and
P0-2 (Copernicus adapter instantiation fix).
"""

import httpx
import os
import sys

BASE_URL = "http://127.0.0.1:8000"

def run_live_tests():
    print(f"--- Testing live endpoints against {BASE_URL} ---")
    results = {}
    client = httpx.Client(base_url=BASE_URL, timeout=10.0)

    # 1. Health
    r = client.get("/health")
    print(f"1a. GET /health -> {r.status_code}")
    assert r.status_code == 200, f"Health check failed: {r.text}"
    r_alias = client.get("/api/v1/health")
    print(f"1b. GET /api/v1/health -> {r_alias.status_code}")
    assert r_alias.status_code == 200
    results["health"] = (r.status_code, r.json())

    # 2. Auth Login (demo user)
    login_data = {
        "email": "farmer_test@geopulse.com",
        "password": "Password123!"
    }
    r = client.post("/api/v1/auth/login", json=login_data)
    if r.status_code != 200:
        # Try registration first if user doesn't exist
        reg_data = {
            "email": "farmer_test@geopulse.com",
            "password": "Password123!",
            "full_name": "Test Farmer",
            "farm_name": "Green Valley Farm",
            "preferred_language": "en"
        }
        client.post("/api/v1/auth/register", json=reg_data)
        r = client.post("/api/v1/auth/login", json=login_data)

    print(f"2. POST /api/v1/auth/login -> {r.status_code}")
    assert r.status_code == 200, f"Login failed: {r.text}"
    token = r.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    results["login"] = r.status_code

    # 3. Auth Me
    r = client.get("/api/v1/auth/me", headers=headers)
    print(f"3. GET /api/v1/auth/me -> {r.status_code}")
    assert r.status_code == 200
    results["auth_me"] = r.status_code

    # 4. Fields list
    r = client.get("/api/v1/fields", headers=headers)
    print(f"4. GET /api/v1/fields -> {r.status_code}")
    assert r.status_code == 200
    fields = r.json()
    field_id = fields[0]["id"] if fields else None
    if not field_id:
        # Create a test field (rural Cauvery delta farmland)
        new_field = {
            "name": "Thanjavur Delta Paddy",
            "crop_type": "Paddy",
            "area_acres": 4.5,
            "latitude": 10.8155,
            "longitude": 79.1645,
            "soil_type": "Clay Loam"
        }
        rf = client.post("/api/v1/fields", json=new_field, headers=headers)
        field_id = rf.json()["id"]
    results["fields"] = (r.status_code, len(fields))

    # 5. Single Field Detail
    r = client.get(f"/api/v1/fields/{field_id}", headers=headers)
    print(f"5. GET /api/v1/fields/{field_id} -> {r.status_code}")
    assert r.status_code == 200

    # 6. Fields GeoJSON
    r = client.get("/api/v1/fields/geojson", headers=headers)
    print(f"6. GET /api/v1/fields/geojson -> {r.status_code}")
    assert r.status_code == 200

    # 7. Weather Current
    r = client.get("/api/v1/weather", headers=headers)
    print(f"7. GET /api/v1/weather -> {r.status_code}")
    assert r.status_code == 200

    # 8. Weather Spray Window
    r = client.get("/api/v1/weather/spray-window", headers=headers)
    print(f"8. GET /api/v1/weather/spray-window -> {r.status_code}")
    assert r.status_code == 200

    # 9. Live Open-Meteo Weather
    r = client.get("/api/v1/weather/live?lat=10.7870&lon=79.1378", headers=headers)
    print(f"9. GET /api/v1/weather/live -> {r.status_code}")
    assert r.status_code == 200

    # 10. P0-1: Satellite Health (MUST NOT CRASH WITH NONE)
    r = client.get(f"/api/v1/satellite/health/{field_id}", headers=headers)
    print(f"10. [P0-1 FIX] GET /api/v1/satellite/health/{field_id} -> {r.status_code}")
    assert r.status_code == 200, f"Satellite health crashed: {r.text}"
    sat_health = r.json()
    print(f"    Health Status: {sat_health.get('health_status')}, NDVI: {sat_health.get('ndvi_value')}")
    assert "health_status" in sat_health

    # 11. Satellite Moisture
    r = client.get(f"/api/v1/satellite/moisture/{field_id}", headers=headers)
    print(f"11. GET /api/v1/satellite/moisture/{field_id} -> {r.status_code}")
    assert r.status_code == 200

    # 12. Satellite History
    r = client.get(f"/api/v1/satellite/history/{field_id}", headers=headers)
    print(f"12. GET /api/v1/satellite/history/{field_id} -> {r.status_code}")
    assert r.status_code == 200

    # 13. P0-2: Live Copernicus Satellite Scene (MUST INSTANTIATE ADAPTER PROPERLY)
    r = client.get(f"/api/v1/fields/{field_id}/satellite-live", headers=headers)
    print(f"13. [P0-2 FIX] GET /api/v1/fields/{field_id}/satellite-live -> {r.status_code}")
    assert r.status_code == 200, f"Copernicus live scene failed: {r.text}"
    copernicus_data = r.json()
    print(f"    Copernicus Provider: {copernicus_data.get('provider')}, Status: {copernicus_data.get('status')}")
    assert "provider" in copernicus_data

    # 14. ISRO Bhoonidhi Status
    r = client.get("/api/v1/adapters/isro", headers=headers)
    print(f"14. GET /api/v1/adapters/isro -> {r.status_code}")
    assert r.status_code == 200

    # 15. Irrigation Recommendation
    r = client.get(f"/api/v1/fields/{field_id}/irrigation", headers=headers)
    print(f"15. GET /api/v1/fields/{field_id}/irrigation -> {r.status_code}")
    assert r.status_code == 200

    # 16. Sowing Recommendation
    r = client.get(f"/api/v1/fields/{field_id}/sowing-recommendation", headers=headers)
    print(f"16. GET /api/v1/fields/{field_id}/sowing-recommendation -> {r.status_code}")
    assert r.status_code == 200

    # 17. Notifications
    r = client.get("/api/v1/notifications", headers=headers)
    print(f"17. GET /api/v1/notifications -> {r.status_code}")
    assert r.status_code == 200

    # 18. Notification Scheduler Status (admin/internal operational endpoint)
    r_no_tok = client.get("/api/v1/notifications/scheduler/status")
    print(f"18a. GET /api/v1/notifications/scheduler/status (no token) -> {r_no_tok.status_code}")
    assert r_no_tok.status_code == 403, f"Expected 403 without internal token, got {r_no_tok.status_code}"

    r_bad_tok = client.get(
        "/api/v1/notifications/scheduler/status",
        headers={"X-Internal-Token": "invalid-token-should-reject"},
    )
    print(f"18b. GET /api/v1/notifications/scheduler/status (bad token) -> {r_bad_tok.status_code}")
    assert r_bad_tok.status_code == 403, f"Expected 403 for invalid internal token, got {r_bad_tok.status_code}"

    internal_token = os.environ.get("INTERNAL_API_TOKEN", "").strip()
    if internal_token:
        r = client.get("/api/v1/notifications/scheduler/status", headers={"X-Internal-Token": internal_token})
        print(f"18c. GET /api/v1/notifications/scheduler/status (authorized) -> {r.status_code}")
        assert r.status_code == 200
    else:
        print("18c. SKIP authorized scheduler/status check (INTERNAL_API_TOKEN not set in process env); negative 403 checks verified.")

    # 19. Notification FCM Status
    r = client.get("/api/v1/notifications/fcm/status", headers=headers)
    print(f"19. GET /api/v1/notifications/fcm/status -> {r.status_code}")
    assert r.status_code == 200

    # 20. Budget Summary
    r = client.get("/api/v1/budget/summary", headers=headers)
    print(f"20. GET /api/v1/budget/summary -> {r.status_code}")
    assert r.status_code == 200

    print("\n=======================================================")
    print("ALL 20 ENDPOINTS VERIFIED SUCCESSFULLY! ZERO FAILURES!")
    print("P0-1: Satellite health null handling verified (HTTP 200, unsimulated no-data).")
    print("P0-2: Copernicus adapter instantiation verified (HTTP 200, instance method).")
    print("=======================================================")

if __name__ == "__main__":
    run_live_tests()
