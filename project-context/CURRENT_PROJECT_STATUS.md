# GeoPulse — Current Project Status

**Date:** November 30, 2026  
**Evaluation Target Deadline:** December 2, 2026  
**Active Development Branch:** `fix/december-2-evaluation-blockers`  
**Base Commit:** `3639efa` (from `main`)  
**Frozen Release Tag:** `v1.0.0-rc1` (`2083d56afe126cc6d5182013f7c388b1cd5599ac`)  
**Preserved Authoritative APK SHA-256:** `49198BAC698DB4650AB06F45944F82E4165F2280C0EA480D9413C0F6A1440998`  

---

## 1. System Health Overview

| Subsystem | Status | Operating Details |
|---|---|---|
| **Android Application** | **HEALTHY / EVALUATION-READY** | Kotlin + Jetpack Compose. 28/28 unit tests passing (`testDebugUnitTest`). Configurable backend URL with automatic `SharedPreferences` persistence. |
| **Backend REST API** | **HEALTHY / OPERATIONAL** | Python 3.11 + FastAPI + Uvicorn on `0.0.0.0:8000`. All 20 endpoints returning HTTP 200. Zero 500 errors. |
| **Primary Database** | **HEALTHY / OPERATIONAL** | Native PostgreSQL 18.7 running on `127.0.0.1:5432` (`geopulse_db`). Strict connection pooling, fail-fast startup, zero silent fallback. |
| **Satellite Intelligence** | **REPAIRED & VERIFIED** | Copernicus Sentinel-2 MSI STAC integration repaired: handles uncalculated raster values gracefully (`P0-1`), adapter instantiated properly (`P0-2`). ISRO Bhoonidhi STAC adapter fast-fails within 3.0s (`P1-4`). |
| **Weather & Irrigation** | **OPERATIONAL** | Open-Meteo live NWP integration for field GPS coordinates. Spray window calculations, FAO-56 Penman-Monteith daily crop water demand in mm and Litres. |
| **Intelligent Notifications** | **OPERATIONAL** | Background scheduler daemon running in `Asia/Kolkata` (IST), PostgreSQL advisory locks for multi-worker deduplication, FCM HTTP v1 delivery with automated simulation fallback. |

---

## 2. Recent Repairs Completed (November 30, 2026)

1. **P0-1: Satellite Health Null Handling:**
   - Files: `backend/services/satellite_engine.py`, `backend/main.py`, `backend/schemas.py`, `app/src/main/java/com/geopulse/app/network/NetworkModels.kt`.
   - Resolution: Replaced fragile float comparison with explicit `None` check. Returns `"status": "No Satellite Observation"`, `"health_tier": "Unavailable"`, with null indices. Preserves real bare soil (`0.0`). Prevents 500 crash.
2. **P0-2: Copernicus Sentinel Adapter Instantiation:**
   - File: `backend/main.py`.
   - Resolution: Instantiated `adapter = CopernicusSentinelAdapter()` before calling `query_latest_scene()`, eliminating `TypeError` missing argument crash.
3. **P0-3: Android Backend Base URL Persistence:**
   - Files: `app/src/main/java/com/geopulse/app/network/ApiClient.kt`, `app/src/main/java/com/geopulse/app/GeoComponents.kt`.
   - Resolution: `setAndPersistBaseUrl` persists URL to `SharedPreferences` (`geopulse_network_config`), formats protocol and trailing slash, and refreshes Retrofit instance. Survived app restarts.
4. **P1-4: Network Timeouts & Graceful Fallback:**
   - Files: `ApiClient.kt`, `backend/adapters/isro_bhoonidhi_adapter.py`.
   - Resolution: Android client read timeout increased to 15s; ISRO Bhoonidhi STAC timeout reduced to 3.0s with fast fallback to authoritative collection registry.

---

## 3. Test Verification Summary

- **Backend Automated Unit Tests:** 68/68 passed (`test_satellite_p0_fixes.py`, `test_production_delivery_closure.py`, `test_weather_accuracy_audit.py`, `test_notification_audit.py`, `test_fcm_notifications.py`).
- **Android Unit Tests:** 28/28 passed (`.\gradlew.bat testDebugUnitTest`).
- **Live HTTP Endpoint Verification:** 20/20 endpoints return HTTP 200 with zero failures.
