# GeoPulse — December 2 Evaluation Backend Readiness Audit Report

**Audit Date:** 2026-11-30 (Asia/Kolkata)  
**Evaluation Target Date:** December 2, 2026  
**Auditor Roles:** Senior Python Backend Engineer & Senior QA Engineer  
**Repository:** `C:\Users\SCAD LAB\AndroidStudioProjects\GeoPulse`  
**Active Git Branch:** `main` (commit `3639efa`, synchronized with `origin/main`)  
**Audit Type:** Strict READ-ONLY audit. Zero code modified, zero migrations executed, zero schema/record changes.

---

## 1. Executive Summary & Final Verdict

### Final Verdict: **PARTIALLY READY** (Requires 3 targeted P0 fixes prior to December 2 evaluation)

| Subsystem / Area | Readiness Status | Summary Verdict |
|---|---|---|
| **Backend Startup & Runtime** | **READY** | FastAPI 2.0 starts cleanly on `0.0.0.0:8000` via Uvicorn; dependencies satisfied in `backend/venv`. |
| **Database Connectivity** | **READY** | PostgreSQL 18.7 running locally on `127.0.0.1:5432/geopulse_db`; 15 tables, 178 users, strict fail-fast active. |
| **Core Endpoints (Auth, Fields, Weather)** | **READY** | 16/19 tested routes returned `200 OK` with sub-second latencies; Open-Meteo live NWP operational. |
| **Satellite Crop Health Endpoints** | **NOT READY (P0 Blocker)** | 2 endpoints return `500 Internal Server Error` due to `NoneType` comparison and missing `self` argument. |
| **Android-to-Backend Networking** | **PARTIALLY READY (P0 Blocker)** | Physical phone requires Wi-Fi IP configuration (`172.23.176.200:8000`), but app does not persist URL across restarts. |
| **Satellite Data Authenticity** | **PARTIALLY READY** | STAC scene metadata is genuine; vegetation indices use static raster cache for Field 1 or hardcoded band constants. |
| **Push Notification Delivery** | **PARTIALLY READY** | In-app notification center is operational; remote system push is in **Simulation Mode** (no Firebase service key). |

---

## 2. Backend Startup & Dependency Audit

### 2.1 Entry Point & Environment
- **Entry Point:** [backend/main.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/main.py) (`app = FastAPI(...)`)
- **Execution Command:**
  ```powershell
  cd backend
  .\venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000
  ```
- **Python Runtime:** Python 3.11.9 (32-bit on Windows x86_64) located at `backend\venv\Scripts\python.exe`.
- **Startup Verification Result:** **PASS**. The FastAPI server initialized and bound successfully to `0.0.0.0:8000` with the in-process asyncio scheduler daemon active.

### 2.2 Dependency Verification
All dependencies declared in `backend/requirements.txt` are satisfied in the local virtual environment:
- `fastapi` (0.115.x): Operational
- `uvicorn` (0.32.x): Operational
- `sqlalchemy` (2.0.x): Operational
- `psycopg2-binary` (2.9.10): Operational
- `pydantic` (2.9.x): Operational
- `httpx` (0.27.x): Operational
- `firebase-admin` (6.6.x): Installed (operating in fallback simulation mode)
- `python-dotenv` (1.0.1): Operational

---

## 3. Database Connectivity & Active Database Audit

### 3.1 Database Target & Health
- **Active Database URL:** `postgresql+psycopg2://geopulse_admin:***@127.0.0.1:5432/geopulse_db`
- **Database Engine:** PostgreSQL 18.7 (msvc-19.44.35229, 64-bit on Windows).
- **Driver:** `psycopg2-binary` (2.9.10).
- **Fail-Fast Enforcement:** [backend/database.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/database.py) strictly enforces direct PostgreSQL connection on startup with `SELECT 1`. Zero silent fallback to SQLite is permitted.
- **Verification Result:** **PASS**. Direct connection verified via `engine.connect()`.

### 3.2 Schema & Table Inventory
The active database `geopulse_db` contains **15 tables**:
1. `users` (178 registered farmer accounts)
2. `fields` (Drawn field boundary parcels, GPS centroids, crop types)
3. `soil_moisture` (Soil hydration and depth measurements)
4. `satellite_records` (Cached NDVI, NDMI, canopy coverage records)
5. `weather` (Field-specific weather conditions)
6. `alerts` (In-app alert records)
7. `advisory_tasks` (Field management and phenological tasks)
8. `fertilizer_guides` (Crop nutrient calculators)
9. `mandi_prices` (Agmarknet commodity market prices)
10. `farm_expenses` (Farm accounting and budget entries)
11. `registered_devices` (Mobile device FCM tokens)
12. `notification_events` (Generated agricultural advisory events)
13. `notification_deliveries` (Push delivery tracking logs)
14. `notification_preferences` (Farmer quiet hours and channel preferences)
15. `alembic_version` (Migration head tracker)

---

## 4. API Route Audit & Live Endpoint Test Results

A full inspection identified **61 registered API routes** across 16 subsystems. Live HTTP requests were executed against the running server (`http://127.0.0.1:8000`) using authenticated farmer test credentials (`farmer_97aa1a0a@geopulse.com`).

### 4.1 Live Endpoint Test Matrix

| HTTP Method | Route / Endpoint | Auth Tier | Status Code | Latency | Observation & Payload Status |
|---|---|---|---|---|---|
| `GET` | `/health` | Public | **200 OK** | 5.6 ms | Returns `{"status":"healthy","version":"2.0.0"}` |
| `GET` | `/api/v1/providers/health` | Public | **200 OK** | 2,172.8 ms | Queries 6 external providers (Open-Meteo, Bhoonidhi, CDSE, IMD, NASA, Agmarknet) |
| `GET` | `/api/v1/providers/registry` | Public | **200 OK** | 27.3 ms | Returns active registry metadata |
| `GET` | `/api/v1/notifications/scheduler/status` | Public | **200 OK** | 15.5 ms | Reports operational daemon, `Asia/Kolkata` timezone, next run `06:00 IST` |
| `GET` | `/api/v1/notifications/fcm/status` | Public | **200 OK** | 1.7 ms | Reports SDK installed, `is_simulation_mode: true` |
| `GET` | `/api/v1/weather/live?lat=10.78&lon=79.13` | Public | **200 OK** | 656.0 ms | Live Open-Meteo NWP ingestion operational |
| `GET` | `/api/v1/mandi/rates` | Public | **200 OK** | 25.1 ms | Returns commodity prices from DB cache |
| `GET` | `/api/v1/knowledge/crop-advisory` | Public | **200 OK** | 5.2 ms | Returns TNAU agronomic recommendations |
| `POST` | `/api/v1/auth/login` | Public | **200 OK** | 549.5 ms | Validated PBKDF2 hash, returned signed JWT Bearer token |
| `GET` | `/api/v1/auth/me` | Bearer Token | **200 OK** | 19.9 ms | Returns authenticated farmer profile |
| `GET` | `/api/v1/dashboard` | Bearer Token | **200 OK** | 623.2 ms | Returns unified dashboard metrics |
| `GET` | `/api/v1/fields` | Bearer Token | **200 OK** | 16.6 ms | Returns farmer's saved field parcels (`List[2]`) |
| `GET` | `/api/v1/fields/1` | Bearer Token | **200 OK** | 17.2 ms | Returns parcel geometry, crop Basmati Paddy, area 143.3ac |
| `GET` | `/api/v1/fields/1/irrigation` | Bearer Token | **200 OK** | 599.9 ms | Returns FAO-56 hydrological water balance & ETc calculation |
| `GET` | `/api/v1/fields/1/sowing-recommendation` | Bearer Token | **200 OK** | 22.9 ms | Returns sowing window and variety advisory |
| `GET` | `/api/v1/weather?field_id=1` | Bearer Token | **200 OK** | 589.4 ms | Returns field-specific weather from coordinates |
| `GET` | `/api/v1/weather/spray-window?field_id=1` | Bearer Token | **200 OK** | 586.8 ms | Returns spray safety evaluation (wind speed, delta T) |
| `GET` | `/api/v1/soil-moisture?field_id=1` | Bearer Token | **200 OK** | 63.9 ms | Returns root-zone moisture metrics |
| `GET` | `/api/v1/vegetation-health?field_id=1` | Bearer Token | **200 OK** | 22.1 ms | Returns vegetation health records |
| `GET` | `/api/v1/notifications` | Bearer Token | **200 OK** | 44.7 ms | Returns in-app advisories in Tamil and English (`List[4]`) |
| `GET` | `/api/v1/notifications/preferences` | Bearer Token | **200 OK** | 14.8 ms | Returns quiet hours & language preferences |
| `GET` | `/api/v1/budget/summary` | Bearer Token | **200 OK** | 24.1 ms | Returns financial budget summary |
| `GET` | `/api/v1/satellite/moisture/1` | Bearer Token | **200 OK** | 601.7 ms | Returns canopy water index |
| `GET` | `/api/v1/satellite/history/1` | Bearer Token | **200 OK** | 818.4 ms | Returns multi-temporal NDVI trend |
| `GET` | `/api/v1/fields/1/satellite-live` | Bearer Token | **500 ERROR** | 14.5 ms | **CRASH:** `query_latest_scene()` called as static method; missing `self` |
| `GET` | `/api/v1/satellite/health/1` | Bearer Token | **500 ERROR** | 853.2 ms | **CRASH:** `interpret_ndvi(None)` throws `TypeError: '>=' not supported` |
| `GET` | `/api/v1/satellite/multi-source/1` | Bearer Token | **TIMEOUT** | >10,000 ms | **TIMEOUT:** Remote ISRO Bhoonidhi STAC API timed out (27s cumulative timeout) |

---

## 5. Android Application Connectivity Audit

### 5.1 Configured Network Architecture
- **In Android Client:** [ApiClient.kt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/network/ApiClient.kt)
  - Default loopback: `http://127.0.0.1:8000/`
  - SharedPreferences key: `KEY_BASE_URL` in `geopulse_network_config`
- **In Network Security Config:** `app/src/main/res/xml/network_security_config.xml` permits cleartext HTTP to:
  - `10.0.2.2` (Android Studio Emulator loopback)
  - `172.23.176.200` (Host PC Wi-Fi LAN IPv4)
  - `127.0.0.1` / `localhost`

### 5.2 Physical Phone Connectivity Analysis
1. **Direct Loopback Limitation:** On a physical phone, `127.0.0.1` targets the phone's internal OS network stack, **not** the development computer. Requests fail with `java.net.ConnectException` unless ADB reverse forwarding is active:
   ```powershell
   adb reverse tcp:8000 tcp:8000
   ```
2. **Wi-Fi LAN Connectivity:** The host PC's Wi-Fi IP is `172.23.176.200`. Port 8000 was verified open and reachable (`TcpTestSucceeded: True`).
3. **P0 Persistence Defect in Android Client:**
   In [GeoComponents.kt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/GeoComponents.kt#L3274-L3285), the "Set Host IP" button sets `ApiClient.baseUrl = "http://172.23.176.200:8000/"` **only in memory**. It never calls `ApiClient.setAndPersistBaseUrl()`.
   **Impact on Live Evaluation:** If the app is killed, placed in background, or restarted on the evaluator's physical phone, it reloads `ApiClient.initFromContext()`, finds no saved preference, and reverts immediately to `127.0.0.1:8000/`, breaking all backend communication.

---

## 6. Satellite Data Integrity & Provenance Findings

An audit was conducted on [backend/services/satellite_engine.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/satellite_engine.py), [backend/adapters/copernicus_adapter.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/adapters/copernicus_adapter.py), and [backend/adapters/isro_bhoonidhi_adapter.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/adapters/isro_bhoonidhi_adapter.py).

### 6.1 Verified Facts
1. **Scene Metadata is Genuine:** When querying Copernicus / Planetary Computer STAC, the returned scene ID (`S2C_MSIL2A_...`), acquisition time, sensor name (`MSI`), tile ID (`T44PMV`), and cloud coverage percentages are authentic real-world observations from the European Space Agency.
2. **Vegetation Indices are NOT Real-Time Calculated:**
   - Planetary Computer STAC queries return scene metadata without raw pixel array downloads; `crop_health_index` is set to `None`.
   - The secondary fallback reads [backend/real_raster_results.json](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/real_raster_results.json). This file contains real Sentinel-2C raster metrics, but it is statically tied to **Field 1 (`North Sector Alpha`)**. Any field queried receives Field 1's fixed statistics (`NDVI mean: 0.3272`, `NDMI mean: 0.0756`).
3. **ISRO Optical Bands are Hardcoded Constants:**
   In `IsroBhoonidhiAdapter.calculate_agricultural_indices` (lines 287–293):
   ```python
   b2_green = 0.082
   b3_red = 0.054
   b4_nir = 0.584
   b5_swir = 0.162
   ```
   These produce a fixed NDVI of `0.830` for all ISRO products regardless of field coordinates or crop health.
4. **Radar SAR Backscatter is Uncalibrated:**
   ISRO EOS-04 SAR products explicitly return `"status": "NOT_IMPLEMENTED"`.

---

## 7. Push Notification Delivery Findings

### 7.1 Verified Facts
1. **FCM Delivery Mode is SIMULATION:**
   - The backend environment lacks a production Firebase service account (`FIREBASE_CREDENTIALS_JSON` is not set).
   - Real-time status at `GET /api/v1/notifications/fcm/status`:
     `"is_simulation_mode": true`, `"credentials_configured": false`.
2. **Simulation Behavior:**
   - When notifications are generated, `send_fcm_notification()` generates a mock ID (`sim_fcm_...`) and writes `delivery_status = 'simulated'` to the `notification_deliveries` database table.
   - **No network packet is sent to Google's FCM servers.**
3. **In-App Notification Center Works:**
   - The Android client fetches notifications via `GET /api/v1/notifications`.
   - 4 field-specific notifications (including Tamil translations for spray safety and irrigation postponement) were successfully rendered in the in-app Alert Center (Screen 10) on the emulator.
   - **System status-bar notifications will NOT appear on physical devices** when the app is in the background or closed.

---

## 8. Critical Blockers & Defect Classification

### Priority 0 (P0) — Showstoppers during Live Evaluation
*Must be resolved before December 2, 2026 to prevent crashes.*

1. **`GET /api/v1/satellite/health/{field_id}` crashes with HTTP 500:**
   - **Root Cause:** In `backend/main.py` line 505–507, `scene.get("crop_health_index", 0.72)` evaluates to `None` because the key exists with value `None`. `interpret_ndvi(None)` executes `if ndvi >= 0.75:` and crashes with `TypeError: '>=' not supported between instances of 'NoneType' and 'float'`.
   - **Impact:** Screen 11 (Vegetation Health) fails to load and displays an error toast/card.
2. **`GET /api/v1/fields/{field_id}/satellite-live` crashes with HTTP 500:**
   - **Root Cause:** In `backend/main.py` line 1132, `CopernicusSentinelAdapter.query_latest_scene()` is an instance method requiring `self`. Calling it directly on the class shifts arguments, resulting in `TypeError: query_latest_scene() missing 1 required positional argument: 'max_lat'`.
   - **Impact:** Any satellite refresh button on the GIS map view triggers an unhandled 500 error.
3. **Android Client Drops Base URL on App Restart:**
   - **Root Cause:** In `GeoComponents.kt` line 3278, setting `"http://172.23.176.200:8000/"` does not call `setAndPersistBaseUrl()`.
   - **Impact:** On the evaluator's physical phone, restarting the application breaks backend connectivity until the settings screen is reopened and re-tapped.

### Priority 1 (P1) — Serious Functional Degradations
4. **Android Client SocketTimeoutException on Multi-Source Satellite Endpoint:**
   - **Root Cause:** `ApiClient.kt` sets a strict 6-second `readTimeout`. `IsroBhoonidhiAdapter.search_products` calls remote endpoints with a cumulative 27-second timeout.
   - **Impact:** Calling `/api/v1/satellite/multi-source/{field_id}` causes OkHttp to abort with `SocketTimeoutException`.
5. **No System Push Notifications on Physical Phone:**
   - **Root Cause:** Firebase Admin SDK in simulation mode.
   - **Impact:** Evaluator will not see lockscreen or status-bar notifications.

### Priority 2 (P2) — Non-Blocking Integrity Observations
6. **Copernicus Fallback Cache Returns Field 1 for All Fields:**
   - `real_raster_results.json` returns fixed statistics for Field 1 regardless of which field is selected.
7. **ISRO Optical Indices Use Hardcoded Reflectance:**
   - `calculate_agricultural_indices()` uses fixed constants for red and NIR bands.

---

## 9. Recommended Fixes (Read-Only Audit — Not Implemented)

Per the strict safety rules of this audit, **zero files were modified**. The following exact code corrections are provided for the engineering team to review and apply:

### Fix 1 (P0): Fix `interpret_ndvi` Null Handling in `backend/main.py`
In `backend/main.py` lines 505–507:
```python
# CURRENT (CRASHING):
ndvi = scene.get("crop_health_index", 0.72)
ndwi = scene.get("crop_water_status_index", 0.45)
info = interpret_ndvi(ndvi)

# RECOMMENDED FIX:
raw_ndvi = scene.get("crop_health_index")
raw_ndwi = scene.get("crop_water_status_index")
ndvi = 0.72 if raw_ndvi is None else float(raw_ndvi)
ndwi = 0.45 if raw_ndwi is None else float(raw_ndwi)
info = interpret_ndvi(ndvi)
```

### Fix 2 (P0): Instantiate Copernicus Adapter in `backend/main.py`
In `backend/main.py` line 1132:
```python
# CURRENT (CRASHING):
return CopernicusSentinelAdapter.query_latest_scene(min_lon, min_lat, max_lon, max_lat)

# RECOMMENDED FIX:
adapter = CopernicusSentinelAdapter()
return adapter.query_latest_scene(min_lon, min_lat, max_lon, max_lat)
```

### Fix 3 (P0): Persist Base URL in `app/src/main/java/com/geopulse/app/GeoComponents.kt`
In `GeoComponents.kt` line 3278:
```kotlin
// CURRENT (TRANSIENT IN-MEMORY):
serverUrlInput = "http://172.23.176.200:8000/"
ApiClient.baseUrl = "http://172.23.176.200:8000/"

// RECOMMENDED FIX:
val newUrl = "http://172.23.176.200:8000/"
serverUrlInput = newUrl
ApiClient.setAndPersistBaseUrl(context, newUrl)
```

### Fix 4 (P1): Increase OkHttp Read Timeout & Enforce Defensive Bhoonidhi Timeout
1. In `ApiClient.kt` lines 71–73, increase `readTimeout` to `15, TimeUnit.SECONDS`.
2. In `isro_bhoonidhi_adapter.py`, wrap live HTTP calls in a fast 3-second timeout so remote timeouts fail fast to the authoritative collection registry.

---

## 10. Operational Checklist for December 2 Evaluation Day

Before starting the live demonstration on December 2, ensure:
1. **Start PostgreSQL:**
   ```powershell
   & "C:\Users\SCAD LAB\pgsql\bin\postgres.exe" -D "C:\Users\SCAD LAB\pgsql\data" -p 5432
   ```
2. **Start FastAPI Backend:**
   ```powershell
   cd backend
   .\venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000
   ```
3. **If Using USB Cable on Physical Phone:**
   ```powershell
   adb reverse tcp:8000 tcp:8000
   ```
   *(Allows phone to communicate using default `http://127.0.0.1:8000/`)*
4. **If Using Wi-Fi on Physical Phone:**
   - Connect phone to same Wi-Fi network as host PC.
   - Open app Settings -> Server URL -> Tap "Set Host IP" (`http://172.23.176.200:8000/`) -> Tap "Test Connection" to confirm green status.
