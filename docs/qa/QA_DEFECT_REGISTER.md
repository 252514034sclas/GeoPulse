# GeoPulse — QA Defect Register (Baseline & Post-Fix Retest Status)

> **Scope:** Independent Real-World QA & Acceptance Pass + Post-Fix Verification  
> **Baseline Commits:** Main `9ae9248e40df8c0c2b58bf6304c31ecb2880dc2f` | Web `0ebc43ec066f4c447c0154a5386845c7e6fffed9`  
> **Fix Branch:** `fix/qa-acceptance-defects` (uncommitted working changes preserved for review; `v1.0.0-rc1` untouched)  
> **QA Environment:** Isolated PostgreSQL DB `geopulse_qa_test` (`:5432`), FastAPI QA (`127.0.0.1:8002`), Vite Web (`127.0.0.1:5175`), Android Emulator `Pixel_10_Pro` (`emulator-5554`, `app-debug.apk` via `adb reverse tcp:8000 tcp:8002`)

---

## Defect Summary by Severity (Baseline vs. Post-Fix)

| Severity | Baseline Open | Fixed & Verified | Remaining Open | Notes |
|---|---:|---:|---:|---|
| **P0 (Critical / Release Blocker)** | `0` | `0` | **`0`** | Zero critical blockers baseline or post-fix. |
| **P1 (Major Functional / Agronomy / GIS Integrity)** | `8` | **`8`** | **`0`** | `DEF-001`–`DEF-008` all fixed and retested live + in automated suites. |
| **P2 (Moderate UX / Farmer Clarity / Validation Hygiene)** | `5` | **`5`** | **`0`** | `DEF-009`–`DEF-013` all fixed and visually/API verified. |
| **P3 (Low / Polish)** | `0` | `0` | **`0`** | None remaining. |
| **Total** | **`13`** | **`13`** | **`0`** | All 13 reproduced defects closed & verified via retest. |

---

## Post-Fix Retest Verification Ledger

| ID | Summary | Fix Location | Verified Post-Fix Retest Result | Status |
|---|---|---|---|---|
| **DEF-001** | Self-intersecting bowtie WKT accepted (`0.0 ac`) | `backend/services/geospatial_engine.py` | `POST /validate-land` rejects bowtie (`HTTP 400`, `Self-intersection[79.165 10.815]`) + `test_01` pass | **VERIFIED FIXED** |
| **DEF-002** | Sub-pixel `15.2 m²` plot marked `HIGH` `AGRICULTURAL` | `backend/services/land_validation_service.py` | Returns `status: "UNCERTAIN"`, `can_register: false`, `"Marked Area Too Small to Confirm"` + `test_02` pass | **VERIFIED FIXED** |
| **DEF-003** | `PUT /fields/{id}` silently ignored `boundary_wkt` | `backend/schemas.py`, `backend/main.py` | `PUT /fields/2` with urban `boundary_wkt` enforces revalidation (`HTTP 422`, `LAND_MIXED`) | **VERIFIED FIXED** |
| **DEF-004** | Web `"Rain fell on plot"` `400` + silent UI | `backend/main.py`, `unified_intelligence_service.py`, `web/src/pages/AdvisoryPage.tsx` | Live Chrome click returned `200 OK` (`rainfall` & `pest_sighting`), green `role="status"` banner, moisture updated `~86%`, plus `role="alert"` error handler tested in Vitest | **VERIFIED FIXED** |
| **DEF-005** | Notifications fabricated `"Measured"` moisture & contradicted Paddy | `backend/services/agricultural_decision_engine.py`, `notification_scheduler.py` | `POST /notifications/evaluate` emitted `0` false irrigation alerts on Farmer A, zero `"Measured"` claim without sensor, zero `92%`, clean Tamil units + `test_04` pass | **VERIFIED FIXED** |
| **DEF-006** | AI Q&A misrouted symptoms, pests, seeds, organic, off-topic, multi-intent | `backend/services/unified_intelligence_service.py` | All 8 failing queries retested live (`rain`->`drainage_rain`, `yellow_leaves`->`crop_diagnosis`, `stem_borer`->`pest_ipm`, `seed_rate`->`seed_sowing`, `weather`->`weather`, `organic`->`organic_ipm`, `multi_banana`->`[irrigation, fertilizer]`, `off_topic`->`scope_guard`) | **VERIFIED FIXED** |
| **DEF-007** | Banana defaulted to Maize seed, generic NPK & Paddy MSP | `backend/services/seed_sowing_engine.py`, `fertilizer_calculator.py`, `unified_intelligence_service.py` | Returns `Banana (Tissue Culture / Suckers)` (`Grand Naine / Poovan`), `~793 suckers`, Banana K-heavy `185 kg/ac` MOP, honest `1400–2900 Rs/q` horticulture band + unknown crop guard | **VERIFIED FIXED** |
| **DEF-008** | Android `15s` OkHttp timeout aborted `Verify & Save` | `app/.../network/ApiClient.kt` (`45s` readTimeout), `land_validation_service.py` | Live `POST /validate-land` latency reduced `14–21s` -> `4.61s` (`4611.8 ms`); Android `validate-land` logged `200 OK` on `:8002` | **VERIFIED FIXED** |
| **DEF-009** | Android floating bottom nav overlapped 4 screens | `app/.../Screen7Activity.kt` (`Column` + `weight(1f)`) | Re-verified visually on Home, Fields, Activity, Profile screenshots (`qa_postfix_*.png`): zero obscured cards or clipped text | **VERIFIED FIXED** |
| **DEF-010** | Android `METADATA_ONLY`, `Healthy` on `No Obs.`, `1 Notices`, blank zoom tiles, missing offline strip | `Screen7Activity.kt`, `PremiumComponents.kt`, `InteractiveSatelliteFarmMap.kt`, `MapLibreGisMap.kt` | Replaced `METADATA_ONLY`, fixed `"1 Notice"`, replaced unverified `Healthy` with `"Verified Parcel"`, capped `maxZoom=16.5` (sharp imagery loaded immediately), separated FABs, added offline banner (`qa_postfix_offline.png`) | **VERIFIED FIXED** |
| **DEF-011** | Duplicate parcel registration allowed | `backend/main.py` (`_ensure_no_duplicate_field`) | Re-submitting `Normal Paddy Plot` rejected `HTTP 409 Conflict` | **VERIFIED FIXED** |
| **DEF-012** | Sequential Overpass timeout caused `14–21s` validation latency | `backend/services/land_validation_service.py` | Concurrent mirror race (`3.0s` cap) reduced worst-case outage latency to `4.61s` | **VERIFIED FIXED** |
| **DEF-013** | Crop mismatch in fertilizer, `"short"` FCM token, Tamil English leak | `backend/main.py`, `unified_intelligence_service.py`, `weather_engine.py` | Fertilizer mismatch adds clear `crop_mismatch_warning`; `fcm_token="short"` returns `422`; Tamil spray string shows `"இலைவழி ஊட்டச்சத்து"` | **VERIFIED FIXED** |

---

## Detailed Defect Register

### DEF-001 — Self-Intersecting Bowtie WKT Polygon Accepted as `AGRICULTURAL` with `0.0 acres`
- **Severity:** `P1` | **Platform:** Backend GIS (`POST /api/v1/fields/validate-land` & registration path) | **Status:** `OPEN (Baseline)`
- **Test Reference:** `LAND-09`
- **Steps to Reproduce:**
  1. Authenticate as `Farmer A` and call `POST /api/v1/fields/validate-land` with bowtie self-intersecting WKT:
     `POLYGON((79.16 10.81, 79.17 10.82, 79.16 10.82, 79.17 10.81, 79.16 10.81))`.
- **Actual Result:** Returned `HTTP 200`, `status: "AGRICULTURAL"`, `can_register: true`, `confidence_level: "HIGH"`, `area_m2: 0.0`, `area_acres: 0.0`.
- **Expected Result:** Reject invalid / self-intersecting topology (`HTTP 422` or structured `INVALID_GEOMETRY` / non-registrable result) with farmer-clear boundary redraw guidance.
- **Evidence:** `scratch/qa_results_baseline.json:360-372` (`land_validation_service.py` checks point count / closing ring without Shapely `is_valid` / `explain_validity` / positive area enforcement).

---

### DEF-002 — Sub-Pixel `5m × 5m` (`15.2 m²`) Parcel Granted `HIGH` Agricultural Confidence
- **Severity:** `P1` | **Platform:** Backend GIS (`land_validation_service.py`) | **Status:** `OPEN (Baseline)`
- **Test Reference:** `LAND-15`
- **Steps to Reproduce:**
  1. Call `POST /api/v1/fields/validate-land` with a tiny `5m × 5m` polygon around rural coordinates (`area_m2: 15.2`).
- **Actual Result:** Returned `HTTP 200`, `status: "AGRICULTURAL"`, `can_register: true`, `confidence_level: "HIGH"`, `area_m2: 15.2`, `area_acres: 0.0`.
- **Expected Result:** Because ESA WorldCover and Sentinel-2 have `10m` (`100 m²`) pixel resolution and `0.0 ac` breaks downstream NPK sizing, tiny parcels below `100 m²` must return `UNCERTAIN` (`can_register: false`) or explicit minimum-parcel-size guidance (`>= 0.025 ac` / `100 m²`).
- **Evidence:** `scratch/qa_results_baseline.json:423-448`.

---

### DEF-003 — `PUT /api/v1/fields/{id}` Silently Ignores `boundary_wkt` While `POST` Endpoints Require `boundary_wkt`
- **Severity:** `P1` | **Platform:** Backend API (`backend/main.py`, `FieldUpdate` schema) | **Status:** `OPEN (Baseline)`
- **Test Reference:** `LAND-12`
- **Steps to Reproduce:**
  1. Send `PUT /api/v1/fields/2` with JSON `{"boundary_wkt": "<Chennai residential polygon>"}`.
  2. Compare against `PUT /api/v1/fields/2` with JSON `{"boundary": "<Chennai residential polygon>"}`.
- **Actual Result:** Sending `boundary_wkt` returned `HTTP 200 OK` and silently preserved the **old rural farmland boundary** without running land validation. Only `{"boundary": "..."}` triggered `HTTP 422` urban rejection.
- **Expected Result:** Accept `boundary_wkt` (alias/fallback in `FieldUpdate`) consistently with `POST /api/v1/fields/draw` and `/validate-land`, and never silently discard an explicit boundary update.
- **Evidence:** `scratch/qa_results_baseline.json:500-520` vs `scratch/qa_results_part2.json:1902-1955`.

---

### DEF-004 — Web `/advisory` Quick Check-In `"Rain fell on plot"` Fails with `HTTP 400` and Zero UI Error Feedback
- **Severity:** `P1` | **Platform:** Web + Backend (`web/src/pages/AdvisoryPage.tsx`, `backend/main.py`) | **Status:** `OPEN (Baseline)`
- **Test Reference:** `WEB-ADV-02`, `API-OBS-01`
- **Steps to Reproduce:**
  1. Open `/advisory` on GeoPulse Web (`http://127.0.0.1:5175`) for any field.
  2. Click the Quick Field Check-In button **"🌧️ Rain fell on plot"**.
- **Actual Result:** Frontend sends `POST /api/v1/fields/{id}/observations` with `observation_type: "rainfall"`. Backend returns **`HTTP 400 Bad Request`**: `{"detail":"Unsupported observation_type 'rainfall'. Allowed: crop_stage, market_price, pest_disease, soil_moisture, soil_sensor, soil_test_npk, weather, yield_record"}`. The UI displays **`0` error banners/toasts** — failing completely silently from the farmer's perspective.
- **Expected Result:** Support `"rainfall"` cleanly as an accepted `observation_type` (updating field observation context) AND render explicit inline/toast error feedback in `AdvisoryPage.tsx` whenever any observation request fails.
- **Evidence:** `scratch/qa_results_baseline.json:1692`, `scratch/qa_results_part2.json:1957-1961`, live Chrome E2E verification (`9586dd0a-32fe-4759-a39f-b770dfddec2c`).

---

### DEF-005 — Notification Engine Fabricates `"Measured root-zone moisture"` Without Sensors, Exposes Raw `%`, and Contradicts Paddy Irrigation Advice
- **Severity:** `P1` | **Platform:** Backend (`services/notification_scheduler.py`) | **Status:** `OPEN (Baseline)`
- **Test Reference:** `AGRI-NOTIF-01`, `E2E-PADDY-04`
- **Steps to Reproduce:**
  1. Evaluate `GET /api/v1/fields/1/irrigation` on `Small Paddy Plot` (`0.16 ac`, no soil sensor connected): returns `NO IRRIGATION NEEDED`, `0 L`, accounting for Paddy flooded/saturated bunds.
  2. Immediately invoke `POST /api/v1/notifications/evaluate` for Farmer A.
- **Actual Result:** Notification engine emitted alert:
  - `title`: `"Irrigation Needed: Small Paddy Plot"`
  - `input_quantity`: `"33,000 Litres (~29.7 mm model estimate)"`
  - `message`: **`"Estimated FAO-56 irrigation requirement... Measured root-zone moisture: 65%."`**
  - `confidence`: `"High (92%)"`
  - `message_ta`: Embeds raw English `"(33,000 Litres (~29.7 mm model estimate))"` and Tamil `"அளவிடப்பட்ட ஈரப்பதம்: 65%"` ("Measured moisture: 65%").
- **Expected Result:** Notifications must NEVER claim `"Measured"` moisture without a connected `soil_sensor`, must delegate to the same Paddy-aware irrigation logic (`UnifiedIntelligenceService` / `IrrigationEngine`) so alerts never contradict the Advisory screen, must not display raw `%` confidence or internal formula jargon, and must localize cleanly in Tamil.
- **Evidence:** `scratch/qa_results_baseline.json:1252-1265`.

---

### DEF-006 — AI Farm Assistant Misroutes Non-Irrigation Questions, Drops Multi-Part Prompts, and Answers Off-Topic Geography Questions
- **Severity:** `P1` | **Platform:** Backend (`POST /api/v1/intelligence/agronomist-ask` / `UnifiedIntelligenceService`) | **Status:** `OPEN (Baseline)`
- **Test Reference:** `AI-01`..`AI-13`
- **Steps to Reproduce:** Call `POST /api/v1/intelligence/agronomist-ask` with various farmer & out-of-scope prompts:
  1. `"It rained heavily yesterday. What should I do?"`
  2. `"My paddy leaves are turning yellow. Why?"`
  3. `"What can I do about stem borer?"`
  4. `"How much seed do I need for this field?"`
  5. `"What is today's weather?"`
  6. `"Do you have organic pesticide options without chemicals?"`
  7. `"How should I water and fertilize my Banana?"`
  8. `"What is the capital of France?"`
- **Actual Result:** Prompts #1–#5 returned `domain: "irrigation"` instead of heavy-rain/drainage, nutrient/yellowing diagnosis, stem-borer IPM, seed rate, or weather. Prompt #6 returned chemical spray postponement (`domain: "spraying"`) instead of organic/non-chemical IPM. Prompt #7 answered only watering and omitted Banana nutrition. Prompt #8 answered `"What is the capital of France?"` with **Paddy irrigation advice** instead of a clear out-of-scope response. Tamil `answer_ta` also contained mostly untranslated English sentences (`scratch/qa_results_part2.json:1853`).
- **Expected Result:** Accurate intent routing across rain/drainage, leaf symptoms, pests (`stem borer`, `leaf folder`, `aphids`, etc.), seed/variety, weather/spray, organic IPM, multi-intent responses, clean Tamil localization, and honest refusal/scoping on off-topic non-agricultural questions.
- **Evidence:** `scratch/qa_results_baseline.json:1081-1177`, `scratch/qa_results_part2.json:1849-1865`.

---

### DEF-007 — Banana Crop Silently Misattributed to Corn/Maize Seed, Paddy Market Band, and Generic `40/30/20` Fertilizer
- **Severity:** `P1` | **Platform:** Backend (`seed_sowing_engine.py`, `fertilizer_calculator.py`, `unified_intelligence_service.py`) | **Status:** `OPEN (Baseline)`
- **Test Reference:** `AGRI-CROP-BANANA-01..03`
- **Steps to Reproduce:** Query sowing, fertilizer, and market endpoints for Farmer D (`Banana 1 Acre`, `Banana`, `0.61 ac`):
  1. `GET /api/v1/fields/9/sowing-recommendation`
  2. `POST /api/v1/fertilizer/calculate` with `crop_type: "Banana"`
  3. `GET /api/v1/intelligence/market-guidance?commodity=Banana`
- **Actual Result:**
  - Sowing returned **`"crop_name": "Corn / Maize"`, `"recommended_variety": "DKC 9108 (Bio-Seed)"`, `total_seed_required_kg: 4.9`** for a Banana field.
  - Fertilizer used fallback `40/30/20` kg/ha N-P-K (mismatching Banana's heavy Potassium demand) while labeling it `"regional ICAR/TNAU N-P-K guideline for Banana"`.
  - Market guidance returned the generic `2180–2650 Rs/quintal` (`modal: 2350`) Paddy default band while naming `"Banana"` and `"MSP"`.
- **Expected Result:** Provide crop-specific agronomic profiles for `Banana` (tissue-culture suckers / TNAU Grand Naine or Poovan guidance, Banana N-P-K split, honest Banana market caveat without MSP mislabeling) — or explicitly state `"unsupported / check local horticultural KVK"` rather than silently substituting Corn/Maize or Paddy defaults.
- **Evidence:** `scratch/qa_results_part2.json:1648-1848`.

---

### DEF-008 — Android `OkHttpClient` `15s` Read Timeout Aborts Live Land Verification While Overpass Mirrors Time Out
- **Severity:** `P1` | **Platform:** Android (`app/src/main/java/com/geopulse/app/network/ApiClient.kt:96`) + Backend (`land_validation_service.py`) | **Status:** `OPEN (Baseline)`
- **Test Reference:** `AND-LAND-01`
- **Steps to Reproduce:**
  1. Open GeoPulse Android on `Pixel_10_Pro` (`app-debug.apk`), enter `Fields -> Trace Boundary`, tap 4 rural paddy corners (`3.5 ac`), and tap **`Verify & Save`**.
- **Actual Result:** Because sequential OSM Overpass timeouts + WorldCover + Sentinel-2 take `14–21s` on backend while `ApiClient.kt:96` sets `.readTimeout(15, TimeUnit.SECONDS)`, Android aborted the request and displayed `"Land Verification Temporarily Unavailable — Could not reach GeoPulse land verification services. Please check your connection and retry"` despite healthy network & server.
- **Expected Result:** Parallelize / bound Overpass/WorldCover/Sentinel-2 checks cleanly on backend (`<= 6s` total worst case) AND raise Android read timeout (`45s`) so live satellite/GIS calls never race-abort prematurely.
- **Evidence:** `ApiClient.kt:96`, live Android screenshot `scratch/qa_android_land_result.png`, `:8002` Uvicorn access logs (`task-22638.log`), and measured backend latency `scratch/qa_results_baseline.json`.

---

### DEF-009 — Android Floating Bottom Navigation Bar Overlaps Screen Content on Home, Fields, Activity, and Profile
- **Severity:** `P2` | **Platform:** Android UI (Compose scaffold / screen bottom spacing) | **Status:** `OPEN (Baseline)`
- **Test Reference:** `AND-UI-01..04`
- **Actual Result:** Verified visually on `Pixel_10_Pro` (`1280×2856`):
  - **Home:** Clips `"What is happening: Normal Paddy Plot root-zone moisture model: 73% (Optimal)"`.
  - **Fields:** Covers `"Data Source: Persisted Field Boundary..."`, `"Soil Moisture 73% (NWP)"`, `"Spray Window Wait"`.
  - **Activity:** Covers `"Upcoming Agricultural Activities"` content.
  - **Profile:** Covers `"Theme & Appearance"` and `"Account Security & Data"`.
- **Expected Result:** Add proper bottom navigation inset / scroll padding (`>= 104–120.dp` or `Scaffold` `innerPadding.calculateBottomPadding()`) across all 4 tabs so zero cards or interactive buttons sit obscured behind the floating bar.
- **Evidence:** `scratch/qa_android_home2.png`, `scratch/qa_android_fields.png`, `scratch/qa_android_activity.png`, `scratch/qa_android_profile.png`.

---

### DEF-010 — Android Exposes Raw Backend Enum (`METADATA_ONLY`), Contradictory Field Badges, `"1 Notices"`, Over-Zoomed Blank Tiles, and Zero Offline Banner
- **Severity:** `P2` | **Platform:** Android UI | **Status:** `OPEN (Baseline)`
- **Test Reference:** `AND-UI-05..09`
- **Actual Result:**
  1. Home `Crop Health` card displays raw backend enum & truncated technical text: **`"METADATA_ONLY · FAO-56 acti..."`**.
  2. Home Map overlay displays **`Soil Water: unavailable`** directly above KPI card showing **`Soil Water: 73% · Optimal`**.
  3. `Fields` & `Activity` display a green **`Healthy`** chip on `Normal Paddy Plot` even when `Crop Health` has **`No Obs.`**.
  4. Home `Farm Alerts` card renders ungrammatical **`"1 Notices"`**.
  5. Initial parcel zoom on Home/Fields exceeds Esri World Imagery max zoom, displaying **`"Map data not yet available"`** until manually zooming out 3 taps; Home Fullscreen Map FAB is partially covered by the parcel overlay card.
  6. Disabling Wi-Fi and mobile data in `Fields` displays zero offline warning banner.
- **Expected Result:** Replace raw enums with plain farmer-facing status text, reconcile map card vs KPI card values, do not label unobserved crops as `Healthy`, fix singular `"1 Notice"`, cap default parcel camera zoom (`maxZoom ~ 16.5`), reposition FAB clear of overlay, and show a subtle honest offline indicator when disconnected.
- **Evidence:** `scratch/qa_android_home2.png`, `scratch/qa_android_fields.png`, `scratch/qa_android_activity.png`, `scratch/qa_android_zoomout.png`, `scratch/qa_android_offline.png`.

---

### DEF-011 — Duplicate Field Boundary Registration Allowed Without Warning or Guard
- **Severity:** `P2` | **Platform:** Backend (`POST /api/v1/fields/draw` / `create_field`) | **Status:** `OPEN (Baseline)`
- **Test Reference:** `LAND-11`
- **Actual Result:** Re-submitting identical field name, crop, and polygon WKT for the same user created a duplicate parcel cleanly (`id=3`, `HTTP 200`), causing Android/Web users to see `"Normal Paddy Plot"` + `"Normal Paddy Plot"` duplicates.
- **Expected Result:** Reject exact duplicate name or near-identical active boundary for the same user (`HTTP 409` or `400`) with a clear farmer-friendly message ("A field with this boundary or name already exists").
- **Evidence:** `scratch/qa_results_baseline.json:476-498`.

---

### DEF-012 — Sequential OSM Overpass Mirror Retries Cause `14–21s` Latency and Unreliable Building Checks
- **Severity:** `P2` | **Platform:** Backend GIS (`backend/services/land_validation_service.py`) | **Status:** `OPEN (Baseline)`
- **Test Reference:** `LAND-01..15`, `PERF-01`
- **Actual Result:** All 3 OSM Overpass mirrors failed sequentially on live queries (`"OSM footprint mirrors timed out or were unreachable"`), leaving `building_count: 0` and inflating validation latency to `14–21 seconds` per parcel (causing Android timeout `DEF-008` and sluggish Web responsiveness).
- **Expected Result:** Query external geospatial providers concurrently with bounded per-source budgets so validation finishes reliably within `4–7s` even during Overpass outages, while preserving honest disclosure of missing OSM evidence.
- **Evidence:** `scratch/qa_results_baseline.json` timing metrics & evidence lists.

---

### DEF-013 — Fertilizer Endpoint Ignores Saved Field Crop Mismatch, Device Endpoint Accepts Invalid `"short"` Token, and Tamil Spray String Leaks English
- **Severity:** `P2` | **Platform:** Backend (`main.py`, `fertilizer_calculator.py`, `weather_engine.py` / `unified_intelligence_service.py`) | **Status:** `OPEN (Baseline)`
- **Test Reference:** `AGRI-FERT-04`, `SEC-DEV-01`, `I18N-01`
- **Actual Result:**
  1. `POST /api/v1/fertilizer/calculate` with `field_id=1` (registered as `Paddy`) and `crop_type="Wheat"` returned `200 OK` Wheat fertilizer schedule without warning or rejection.
  2. `POST /api/v1/notifications/devices/register` accepted `"fcm_token": "short"` (`HTTP 200 OK`).
  3. Tamil spray banner string embedded untranslated English `"Foliar Nutrient"` (`scratch/qa_results_part2.json:84`).
- **Expected Result:** Validate minimum plausible FCM token length/characters (`>= 20` chars, no whitespace), warn/flag or guard `field_id` crop mismatches, and translate `"Foliar Nutrient"` cleanly in Tamil strings.
- **Evidence:** `scratch/qa_results_baseline.json:1004-1005`, `scratch/qa_results_part2.json:84`, `scratch/qa_results_part2.json:1964-1966`.
