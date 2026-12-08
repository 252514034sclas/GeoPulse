# 01 — GeoPulse Project Overview

> **Verification Legend (Strictly Applied Across All Study Docs):**
> - **VERIFIED**: Directly observed in source code, config, tests, or tool output in the current workspace.
> - **PARTIALLY VERIFIED**: Implemented/configured with documented gaps, partial runtime coverage, or credential dependencies.
> - **UNVERIFIED**: Present in code or CI/device environment without end-to-end runtime verification in this pass (e.g., physical phone runtime or external paid/optional accounts).
> - **PLANNED**: Referenced in roadmaps/docs or stubbed in profiles, not yet implemented cleanly.

---

## 1. What Is GeoPulse? (Plain-Language Elevator Summary)

GeoPulse is a **bilingual (English & Tamil) agricultural decision-support and geospatial field monitoring platform** consisting of:
1. A **Python FastAPI Backend** (`backend/`, 80 API endpoints, `v2.0.0`),
2. A **PostgreSQL 18 Relational Database** (with SQLite local fallback when `DATABASE_URL` is unset),
3. A **Jetpack Compose Android App** (`app/`, Kotlin `2.2.10`, MapLibre Native `11.11.0`, Firebase Cloud Messaging), and
4. A **React + TypeScript Web App** (`web/`, Vite `6.1`, MapLibre GL `5.1`, Recharts, TanStack Query v5).

**[VERIFIED]** Both clients connect to the **exact same FastAPI backend and PostgreSQL database**. All heavy science—geodesic boundary math, satellite parcel validation, FAO-56 water balance hydrology, fertilizer N-P-K stoichiometry, weather spray safety, and push alert rules—runs **once on the server**, avoiding duplicated domain logic on clients.

---

## 2. Core Problem Statement

Smallholder farmers face four practical problems that generic weather or manual farm apps handle poorly:
1. **Unverified Parcels / Non-Agricultural Land Registration:** Generic farm apps blindly calculate crop water or urea quantities even if a user draws a boundary over a house, apartment, factory, or parking lot. GeoPulse enforces a shared multi-source **Land Suitability & Building Detection Gate** (`LandValidationService`).
2. **Dead Ends & Fabricated Metrics:** Cloud cover blocks optical satellites during monsoon seasons, rural soil probes are rare, and market/weather feeds drop offline. Rather than inventing fake numbers or crashing, GeoPulse uses a **multi-tier fallback hierarchy** that explicitly tags every value (`MEASURED`, `OBSERVED`, `PROVIDER_FORECAST`, `MODEL_ESTIMATED`, `AI_INFERRED`, `HISTORICAL`, `USER_REPORTED`, `UNKNOWN`).
3. **Chemical Drift & Wasted Irrigation:** Spraying pesticides in high wind/gusts or high evaporation ($\Delta T$) wastes money and scorches leaves; pumping groundwater right before 48-hour rain wastes water and leaches nitrogen.
4. **Language & Mobile Accessibility:** Interfaces support **English and Tamil (`தமிழ்`)** and mobile-first responsive screens (`320px+` browsers and Android API `26–37`).

---

## 3. Capabilities Maturity Matrix (Honest Status Summary)

| Capability | Status | Exact Truth Observed in Code |
| :--- | :--- | :--- |
| User Auth, PBKDF2-HMAC-SHA256 (600k), HS256 JWT, Anti-IDOR | **VERIFIED** | [auth_service.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/auth_service.py), [main.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/main.py) |
| Field CRUD, WKT/GeoJSON Area Calculation, Spatial Point-in-Polygon | **VERIFIED** | [geospatial_engine.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/geospatial_engine.py) |
| Shared Land Suitability & Building Detection (OSM + WorldCover + Sentinel-2) | **VERIFIED** | [land_validation_service.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/land_validation_service.py) — tested against live urban, mixed, and rural farmland imagery |
| FAO-56 Penman-Monteith Water Balance & NRCS Effective Rainfall | **VERIFIED** | [irrigation_engine.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/irrigation_engine.py) |
| Open-Meteo NWP Live Weather, Hourly Spray Window & Stull (2011) $\Delta T$ | **VERIFIED** | [open_meteo_adapter.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/adapters/open_meteo_adapter.py), [weather_engine.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/weather_engine.py) |
| Sentinel-2 L2A Live Windowed Raster NDVI/NDMI via Planetary Computer STAC | **VERIFIED** | [raster_processing_service.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/raster_processing_service.py) |
| Deterministic Unified Intelligence & Keyword Agronomist Brief (`en`/`ta`) | **VERIFIED** | [unified_intelligence_service.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/unified_intelligence_service.py) *(deterministic rule synthesis; no external LLM API)* |
| GeoPulse Web (9 Pages, Satellite/Hybrid/OSM MapLibre, 9-Viewport Responsive) | **VERIFIED** | [web/src/App.tsx](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/web/src/App.tsx), [FieldMapLibre.tsx](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/web/src/components/FieldMapLibre.tsx) |
| Android App (Kotlin + Compose + MapLibre 11.11 + Land Validation + Unit Tests) | **PARTIALLY VERIFIED** | Compiled (`lintDebug`, `testDebugUnitTest` 37 tests pass); live physical device UI was audited on earlier `v1.0.0-rc1` APK, not re-attached for the newest land-validation edits |
| Firebase Cloud Messaging (5 Channels + PostgreSQL Advisory Lock Scheduler) | **PARTIALLY VERIFIED** | Tested with Firebase mocks, credential validation tests, and Android manifest/service code; real end-to-end delivery requires configured `FIREBASE_CREDENTIALS*` + registered device token |
| ISRO / NRSC Bhoonidhi Integration | **PARTIALLY VERIFIED** | Public STAC catalog discovery (`63` collections) works; Resourcesat `LISS-III` optical archive download/NDVI works with `BHOONIDHI_*` creds (DN ratios, uncalibrated); `EOS-04 SAR L2A/L2B` soil moisture retrieval is `NOT_IMPLEMENTED` |
| AGMARKNET Live APMC Mandi Prices | **PARTIALLY VERIFIED** | Real `api.data.gov.in` client works when `AGMARKNET_API_KEY` is set; returns `[]` / `UNAVAILABLE` otherwise and uses MSP/comparable reference bands in `UnifiedIntelligenceService` |
| Password Reset Email Delivery (`SMTP`) | **PARTIALLY VERIFIED** | Real `smtplib` code in [email_service.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/email_service.py); returns `DELIVERY_UNAVAILABLE` honestly unless `SMTP_HOST`/`SMTP_USER` are set |
| India Meteorological Department (`IMD_MAUSAM`) API | **PLANNED / REFERENCE ONLY** | Listed in [provider_registry.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/provider_registry.py) as `INTEGRATED_REFERENCE`; no live IMD HTTP adapter exists |
| Web Background Push Notifications (`VAPID` / Service Worker) | **PLANNED** | Web UI explicitly discloses that browser notifications work only in foreground while GeoPulse Web is open; background push requires Android app |
| Open-Source LICENSE File | **PENDING** | No `LICENSE` or `NOTICE` exists at repo root yet (`README.md` notes `License - Pending`) |

---

## 4. Documentation vs Actual Code Contradictions (Know These Before Evaluation!)

Evaluators love checking whether you know the **live state of your repository** vs older Markdown files:

1. **Backend Test Count:** Older docs (`README.md`, `CONTRIBUTING.md`, `TESTING_AND_VALIDATION.md`) say **12 CI modules / 125 tests**. Current [backend.yml](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/.github/workflows/backend.yml) actually runs **14 modules / 144 unit tests** (adds `test_unified_ai_intelligence.py` and `test_land_validation.py`).
2. **Android Test Count & Navigation Architecture:** Older docs say **28** or **34** unit tests; current `app/src/test/` contains **6 test files with 37 `@Test` methods**. `AndroidManifest.xml` declares **31 Activities** (`MainActivity` + 6 Auth/Splash/Welcome/Onboarding + `Screen7`..`Screen30`), though `Screen7Activity` consolidates the main 4-tab hub (`Home`, `GIS Map`, `Advisory`, `Profile`), leaving `Screen8`, `Screen9`, and `Screen23` with zero in-app navigation callers.
3. **API Route Count:** `CHANGELOG.md` and `OPENCODE_HANDOVER_REPORT.md` mention **61** routes; current [main.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/main.py) defines **80** `@app.*` decorators. Meanwhile `backend/README.md` is severely stale (describes 7 seeded endpoints) and `LOCAL_DEVELOPMENT.md` mentions a non-existent `/api/v1/weather/status` route.
4. **JWT Token Expiry:** `docs/api/API_REFERENCE.md` lists default expiry as `86,400s` (24h). Current [auth_service.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/auth_service.py#L58) defaults `ACCESS_TOKEN_EXPIRE_SECONDS` to **`604,800s` (7 days)**.
5. **SQLite Fallback vs Postgres Fail-Fast:** Some `project-context/` notes claim PostgreSQL is enforced with zero SQLite anywhere. Actual [database.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/database.py) defaults to local SQLite (`geopulse.db`) **if** `DATABASE_URL` is unset (for quick clone/CI), and strictly fails fast (`RuntimeError`, zero fallback) **only when** `DATABASE_URL` configures `postgres://` or `postgresql://`.
6. **Notification Channels Count:** Older context docs say **4** channels; current Android & `fcm_service.py` implement **5** (`geopulse_critical`, `geopulse_weather`, `geopulse_irrigation`, `geopulse_crop_health`, `geopulse_agronomy`).
7. **GeoPulse Web Omission in Legacy Docs & CI:** Older architecture/test docs omit `web/` and `.github/workflows/` does not yet include a Web CI job (Vitest & Vite build were run locally instead).
8. **AGMARKNET Adapter Fallback Contradiction:** Older docs say `AgmarknetAdapter` returns a hardcoded benchmark catalog when unconfigured. In current code, [`AgmarknetAdapter`](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/adapters/agmarknet_adapter.py) returns `[]` cleanly when `AGMARKNET_API_KEY` is absent; comparable MSP/seasonal market bands are explicitly separated inside `UnifiedIntelligenceService.resolve_market()` and tagged as `HISTORICAL` / `MODEL_ESTIMATED`.
9. **Deprecated Security Findings Already Fixed:** November handover docs flagged weak `SECRET_KEY` fallback, public `/notifications/scheduler/trigger`, and cleartext Android HTTP. All are now remediated (`auth_service.py` enforces startup secret validation, `main.py` enforces `X-Internal-Token` / `X-Admin-Token`, and Android `network_security_config.xml` sets `cleartextTrafficPermitted="false"`).
