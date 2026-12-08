# GeoPulse — Baseline & Post-Fix QA Test Case Execution Log

> **Baseline Commits:** Main `9ae9248e40df8c0c2b58bf6304c31ecb2880dc2f` | Web `0ebc43ec066f4c447c0154a5386845c7e6fffed9`  
> **Post-Fix Branch:** `fix/qa-acceptance-defects` | **QA Servers:** `geopulse_qa_test` (`:5432`), Uvicorn (`:8002`), Vite (`:5175`), `emulator-5554`

---

## Automated Unit & Build Suites (Post-Fix Final Run)

| Suite | Command | Outcome | Counts |
|---|---|---|---|
| **Backend Unit & QA Regression Suite (15 modules)** | `python -m unittest test_qa_acceptance_regressions.py ... test_land_validation.py` | **PASS** | `150` ran (`1` skipped, `0` failures, `27.60s`) |
| **Web Unit & Component Suite** | `npm.cmd test -- --run` (Vitest) | **PASS** | `18` passed (`0` failed, `0.85s` test run) |
| **Web TypeScript & Vite Prod Build** | `tsc --noEmit && vite build` | **PASS** | `0` errors (`2142` modules, `6.46s`) |
| **Android Build & JVM Unit Tests** | `./gradlew.bat assembleDebug testDebugUnitTest --rerun-tasks --no-daemon` | **PASS** | `BUILD SUCCESSFUL` (`45` tasks executed, `37` JUnit tests `0` failed) |

---

## Functional, E2E, GIS, Agronomy, AI & Fault-Injection Cases

| Test ID | Scenario | Layer | Observed Result | Verdict | Defect |
|---|---|---|---|---|---|
| **QA-AUTH-01** | Register Personas A–G + Web Farmer G | API + Web | All created (`200/201`); Farmer G shows 0-field onboarding | **PASS** | — |
| **QA-AUTH-02** | Login rate limiting (12 calls/60s) | API + Web | Calls 1–10 `200`, calls 11–12 `429 Too Many Requests`; countdown shown on Web | **PASS** | — |
| **QA-AUTH-03** | Forgot Password without SMTP | API + Web | `200` with `email_sent: false`, `DELIVERY_UNAVAILABLE` honest message | **PASS** | — |
| **QA-AUTH-04** | Expired JWT rejection (`-900s`) | API | `HTTP 401 Could not validate credentials` | **PASS** | — |
| **QA-SEC-01..06** | Unauth `401`, IDOR `403`, SQLi, Weak pw `422`, CORS | API | All enforced cleanly | **PASS** | — |
| **QA-SEC-07** | Register malformed FCM token `"short"` | API | Baseline `200` -> **Post-fix `422 Unprocessable Entity`** | **FIXED -> PASS** | `DEF-013` |
| **QA-DB-01** | Bad PostgreSQL port `59999` startup check | Backend | Exited `1` (`RuntimeError`); zero SQLite fallback | **PASS** | — |
| **LAND-01..04** | Chennai Urban Apt, Industrial Ambattur, Thanjavur Paddy, Commercial | API + Web | Urban/Industrial/Commercial blocked (`BUILT_UP`); Thanjavur Paddy allowed (`AGRICULTURAL`) | **PASS** | — |
| **LAND-05..07** | Mixed/Water/Dryland & Rural Groundnut + Banana parcels | API | Non-farm flagged/blocked; Rural Groundnut (`2.94 ac`) & Banana (`0.61 ac`) registered `200` | **PASS** | — |
| **LAND-08** | Malformed WKT (`<3` points) | API | Rejected `400/422` | **PASS** | — |
| **LAND-09** | Self-intersecting bowtie WKT (`area_m2: 0.0`) | API | Baseline `200 HIGH` -> **Post-fix `400` (`Self-intersection`)** | **FIXED -> PASS** | `DEF-001` |
| **LAND-10** | Ocean / `(0.0, 0.0)` polygon | API | Rejected (`NON_AGRICULTURAL` / blocked) | **PASS** | — |
| **LAND-11** | Duplicate boundary & name submit (`Normal Paddy Plot`) | API | Baseline created duplicate `id=3` -> **Post-fix `409 Conflict`** | **FIXED -> PASS** | `DEF-011` |
| **LAND-12** | `PUT /fields/{id}` boundary edit with `boundary_wkt` vs `boundary` | API | Baseline ignored `boundary_wkt` -> **Post-fix `422 LAND_MIXED`** | **FIXED -> PASS** | `DEF-003` |
| **LAND-15** | Tiny `5m×5m` (`15.2 m²`, `0.0 ac`) polygon | API | Baseline `200 HIGH` -> **Post-fix `UNCERTAIN` (`can_register: false`, `4.61s`)** | **FIXED -> PASS** | `DEF-002` |
| **LAND-16** | Live Overpass mirror latency | API + Android | Baseline `14–21s` + Android `15s` timeout -> **Post-fix `4.61s` concurrent race + Android `45s` timeout (`200 OK`)** | **FIXED -> PASS** | `DEF-008`, `DEF-012` |
| **AGRI-IRR-01..04** | Paddy normal, standing water, heavy rain (`110 mm`), late maturity | API + Web | All returned crop/stage/water-appropriate `NO IRRIGATION NEEDED` (`0 L`) | **PASS** | — |
| **AGRI-IRR-05** | Groundnut sandy-loam high-depletion split irrigation | API | Split `5 × 24.6 mm (99,468 L/cycle)` respecting `30 mm` hydraulic limit | **PASS** | — |
| **AGRI-IRR-06** | Sensor vs Non-Sensor moisture comparison (`soil_sensor`) | Core Engine | Non-sensor = `MODEL_ESTIMATED`; with sensor = `MEASURED` (`HIGH`, `QA LoRa Sensor`) | **PASS** | — |
| **AGRI-BANANA-01** | Banana sowing, fertilizer, market guidance | API | Baseline gave Maize/Paddy defaults -> **Post-fix `Banana (Tissue Culture / Suckers)` `~793 suckers`, `185 kg/ac` MOP, `1400–2900 Rs/q` horticulture band** | **FIXED -> PASS** | `DEF-007` |
| **AGRI-FERT-04** | Fertilizer crop mismatch (`field_id=1` Paddy, `crop_type=Wheat`) | API | Baseline gave no warning -> **Post-fix `safety_tips[0]` explicit `Crop mismatch notice`** | **FIXED -> PASS** | `DEF-013` |
| **AGRI-NOTIF-01** | Notification evaluate on Farmer A Paddy (`0.16 ac`, no sensor) | API | Baseline claimed `"Measured 65%"` + `33k L` -> **Post-fix reconciled (`0` false alerts, `0` Measured claims)** | **FIXED -> PASS** | `DEF-005` |
| **AI-01..04** | Core Q&A (water, spray, NPK, market) | API | Accurate grounded responses | **PASS** | — |
| **AI-05..12** | Heavy rain, yellow leaves, stem borer, seed rate, weather, organic IPM, multi-intent Banana, off-topic `"capital of France"` | API | Baseline misrouted all 8 -> **Post-fix all 8 routed accurately (`drainage_rain`, `crop_diagnosis`, `pest_ipm`, `seed_sowing`, `weather`, `organic_ipm`, `[irrigation, fertilizer]`, `scope_guard`)** | **FIXED -> PASS** | `DEF-006` |
| **WEB-E2E-01** | Register -> Fields -> All 7 Advisory Sections -> Irrigation -> Satellite -> Weather -> Market/Expenses -> Notifications -> Settings | Chrome | All E2E flows verified cleanly | **PASS** | — |
| **WEB-ADV-02** | Click `"🌧️ Rain fell on plot"` & `"🐛 Spotted leaf/pest issue"` on `/advisory` | Chrome + API | Baseline `400` silent fail -> **Post-fix `200 OK` + green `role="status"` banner + moisture updated `~86%`** | **FIXED -> PASS** | `DEF-004` |
| **WEB-RESP-01..09** | Responsive overflow & overlap checks across 9 viewports (`320×640` to `1920×1080`) | Chrome | `18/18` viewport-page sweeps + earlier `320`/`390` checks passed (`0` overflow, `0` overlap) | **PASS** | — |
| **FAULT-01..02** | Weather/NASA outage Tier 3B & 4; Mandi `502` HTML corruption | Core Engine | Honest `HISTORICAL`/`MODEL_ESTIMATED` low-confidence degradation, zero crash | **PASS** | — |
| **AND-E2E-01** | Cold launch (`1384–1571 ms`), Onboarding, Login, Notification perm, GPS Denied, Fields, Activity, Profile, Rotation, Offline banner | `emulator-5554` | **Post-fix verified:** `0` overlaps, sharp `16.5`-capped tiles, `Offline mode` banner, `validate-land 200 OK`, clean `Verified Parcel` & `1 Notice` copy | **FIXED -> PASS** | `DEF-008..010` |
| **AND-PUSH-HW** | Physical hardware GMS background push notification | Physical Device | No physical Android hardware attached (`adb devices`: emulator only) | **BLOCKED** | — |
