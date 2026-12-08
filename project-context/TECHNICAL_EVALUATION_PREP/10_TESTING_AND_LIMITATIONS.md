# 10 — Testing Inventory, CI/CD & Known Limitations

---

## 1. Current Verification Inventory (Observed Counts Only)

### A. Backend Automated Offline CI Suite (`14 Modules`, `144 Tests` — Verified `OK` in `16.575s`)
Defined in [`.github/workflows/backend.yml`](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/.github/workflows/backend.yml) (runs `python -m compileall backend/` + `unittest` under isolated `SECRET_KEY` with external network/Firebase calls mocked where deterministic):
1. `test_data_integrity_security.py`: Auth security, secret validation, anti-IDOR, GeoJSON null geometry serialization.
2. `test_unified_ai_intelligence.py`: 5-tier moisture/weather/fertilizer/market/yield fallbacks, farmer observation cascade, `_cap_confidence`.
3. `test_production_delivery_closure.py`: Advisory locking (`pg_try_advisory_lock`), email recovery honest failure (`DELIVERY_UNAVAILABLE`), scheduler endpoints.
4. `test_fcm_notifications.py`: 7 agronomic alert rules, quiet hours (`22:00–06:00 IST`), cooldown deduplication, EN/TA alerts.
5. `test_fcm_real_integration.py`: 5 FCM channels, multicast delivery, stale token deactivation, missing/invalid credential handling without credential leakage.
6. `test_satellite_p0_fixes.py`: Sentinel-2 cloud masking, null NDVI honesty, zero fabricated samples.
7. `test_scientific_rigor.py`: FAO-56 physical constants, NRCS curve number ($I_a = 3.2\text{ mm}$), Stull (2011) $\Delta T$, geodesic polygon area.
8. `test_weather_accuracy_audit.py`: Open-Meteo fields, gust thresholds, forecast safety.
9. `test_open_meteo_no_fabrication.py`: Preserves `None` when provider omits metrics (no fake `0.0` temperature/precip).
10. `test_provider_health_honesty.py`: Unconfigured providers report `NOT_CONFIGURED` / `PARTIAL_CONFIGURATION` cleanly.
11. `test_notification_audit.py`: Audit log creation, preference filtering.
12. `test_final_release_security.py`: PBKDF2 `600,000` iterations, legacy 100k auto-upgrade on login, cross-tenant boundaries.
13. `test_field_security_regression.py`: Cross-user 403/404 enforcement, `sowing_date` updates.
14. [`test_land_validation.py`](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/test_land_validation.py) (**13 Scenarios**): Residential, apartment/commercial, factory/industrial, parking, cultivated cropland, minor farm shed (`< 5%`), mixed farmland+building, missing OSM + bare soil (`UNCERTAIN`), cloudy Sentinel-2 (`UNCERTAIN`), full provider outage (`UNAVAILABLE`), `PUT` boundary re-validation, cross-user `403` validation rejection, `POST /api/v1/fields` bypass rejection `422` + downstream suitability blocking across all agricultural services.

### B. Backend Live PostgreSQL & Live Provider Integration Suites (Verified Passing)
- `test_api.py`: **24/24** live FastAPI + PostgreSQL domain workflows against rural Cauvery delta coords (`10.8155, 79.1650`).
- `test_empty_and_multi_field_state.py`: **5/5** phases (zero-field account, single field, multi-field switching, cross-account 403 anti-IDOR, 401 unauthenticated).
- `test_multi_user_isolation.py`: **100% pass** (registration bounds, expired JWT 401, strict Account A vs Account B isolation).
- `test_intelligence_endpoints_live.py`: **7/7** live intelligence module checks.
- `test_live_endpoints_p0_verification.py`: **20/20** endpoints verified against live Uvicorn (`:8000`) + PostgreSQL (`18.7`), confirming live suitability gate on Field `222` (`Restricted (BUILT_UP)`, `NDVI: None`). *(Note: step `18c` positive `INTERNAL_API_TOKEN` scheduler test was skipped because `INTERNAL_API_TOKEN` was unset in shell env, while negative `403` checks passed.)*
- **Direct Live Multi-Source Imagery Validation Probes:** Verified real ESA WorldCover + Sentinel-2 L2A + Overpass responses across accepted Thanjavur farmland, Thanjavur edge farmland, rejected Chennai urban block (`82.81%` built-up), rejected Thanjavur fringe mixed parcel (`20.53%` built / `27.92%` crop), and guarded Chennai industrial tree edge (`UNCERTAIN`).

### C. Android Tests & CI ([`.github/workflows/android.yml`](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/.github/workflows/android.yml), `release-publish.yml`)
- **6 Kotlin test files (`37` `@Test` methods):** `./gradlew.bat testDebugUnitTest --no-daemon` -> **BUILD SUCCESSFUL**. Includes [`SecurityAndFieldIntegrityTest.kt`](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/test/java/com/geopulse/app/SecurityAndFieldIntegrityTest.kt) testing ownership checks, deep-link allowlist, intent sanitization, `422 BUILT_UP`/`MIXED` outcome parsing, `UNCERTAIN`/`AGRICULTURAL` handling, and `UNAVAILABLE` offline safety via dynamic `Proxy` over `GeoPulseApiService`.
- `./gradlew.bat lintDebug --no-daemon` -> **BUILD SUCCESSFUL** (runs locally; CI workflow runs unit tests only).

### D. Web Unit Tests, Build & Live Browser E2E (`web/`)
- `tsc --noEmit`: **0 errors**.
- `npm.cmd test` ([`GeoPulseWeb.test.tsx`](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/web/src/test/GeoPulseWeb.test.tsx)): **15/15 Vitest tests passed** (mocks `apiClient` cleanly to test farmer UI workflows, all 5 `LandValidationCard` states, `FieldsPage` built-up rejection, mobile nav, and map toolbar toggles).
- `npm.cmd run build`: Clean Vite production bundle (`web/dist/`) verified free of secrets/jargon strings.
- **Live Browser E2E (`http://127.0.0.1:5173`):** Verified user signup -> zero-field onboarding -> live Chennai `BUILT_UP` rejection (`93%` built-up, `NDVI 0.20`) -> Cauvery farmland save (`2.94 acres`) -> `Hybrid`/`Satellite View`/`Road Map` tile loading (`HTTP 200`) with persistent green field polygons -> **`0` horizontal overflow (`scrollWidth <= innerWidth`) across all 9 target viewports (`320×640` through `1920×1080`)**.

---

## 2. What Tests Prove vs What Remains Unverified

| What Is Proven | What Is NOT Proven (Honest Gaps) |
| :--- | :--- |
| FastAPI security, IDOR blocking, PostgreSQL transactions, Alembic schema, land validation thresholds, scientific formulas, & fallback logic work deterministically and against real DB + live imagery. | Public Overpass API rate-limiting can still drop footprint requests during bursts (`missing_or_unavailable_sources` logged cleanly). |
| Web responsive UI & real Browser->FastAPI->Postgres->Satellite E2E works across all 9 screen sizes without overflow or JS errors. | Web automated tests are **not yet wired into `.github/workflows/`**; no headless Chromium Playwright suite exists permanently in repo CI. |
| Android unit tests (`37`) + `lintDebug` compile cleanly after adding Land Validation and `v1.0.0-rc1` APK baseline (`0D7C...E1850`) exists cleanly. | Updated post-land-validation **Android UI (`Screen7Activity`) was not re-tested on a physical Android phone** or Compose UI instrumented test (`connectedAndroidTest`); earlier physical device QA was run on `v1.0.0-rc1` prior to Web + Land Validation additions. |
| Live FCM failure/channel unit tests & simulation mode work without secret exposure. | Live device-to-phone FCM push delivery depends on configuring real `FIREBASE_CREDENTIALS` on host/server + testing with a physical Google Play Services token. |
| Rate limiter, PBKDF2 600k, HS256 JWT work cleanly in single-process ASGI deployment. | `InMemoryRateLimiter` state is per-process (not Redis-backed for horizontal multi-container scaling); SMTP email & AGMARKNET live feeds depend on external keys; no root `LICENSE` file exists yet. |
