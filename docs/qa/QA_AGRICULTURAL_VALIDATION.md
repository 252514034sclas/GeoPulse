# GeoPulse — Agricultural & Scientific Validation Report (Baseline)

> **Evaluation Goal:** Verify whether GeoPulse recommendations help real farmers make safe, honest, crop-appropriate decisions without inventing measured sensor data or applying mismatched crop formulas.  
> **Baseline Commits:** Main `9ae9248e40df8c0c2b58bf6304c31ecb2880dc2f` | Web `0ebc43ec066f4c447c0154a5386845c7e6fffed9`  
> **Post-Fix Retest:** Verified on `fix/qa-acceptance-defects` against `:8002` / `:5175` & `Pixel_10_Pro` (`scratch/qa_post_fix_retest.json` + live Banana & Browser retests) — all agronomy, AI routing, provenance, and GIS defects resolved cleanly.

---

## 1. Provenance & Anti-Fabrication Audit (Measured vs. Farmer-Reported vs. Model-Estimated)

| Check | Endpoint / Screen | Baseline -> Post-Fix Verified Outcome | Verdict |
|---|---|---|---|
| **Soil moisture without hardware sensor** | `GET /api/v1/fields/8/irrigation`, Web `/advisory`, `/irrigation` | `MODEL_ESTIMATED` (`Open-Meteo NWP Root-Zone Water Balance (FAO-56 AWC)`) with explicit field-feel caveat. | **PASS** |
| **Soil moisture WITH `soil_sensor` observation** | `UnifiedIntelligenceService.resolve_soil_moisture(field_8)` | Switched cleanly to `MEASURED`, `HIGH`, `source: "QA LoRa Sensor"`, `value: 31.5`. | **PASS** |
| **Notification Engine moisture provenance** | `POST /api/v1/notifications/evaluate` (Farmer A, **no sensor**) | Baseline emitted `"Measured root-zone moisture: 65%"` + `"High (92%)"` (`DEF-005`). **Post-fix:** Reconciled with Paddy water balance (`0` false alerts on Farmer A; model alerts state `"Estimated root-zone moisture (weather & soil model)"` with honest tier confidence). | **FIXED -> PASS** |
| **Weather & NASA POWER total outage** | `UnifiedIntelligenceService.resolve_weather` (mocked timeout) | Tier 4 degraded honestly to `HISTORICAL`, `VERY_LOW`, `is_live: false`, visual wind/sky caution. | **PASS** |
| **Sentinel-2 unobserved / cloudy parcel** | Web `/satellite` & `GET /api/v1/satellite/health/{id}` | Honest `"Waiting for clear sky"` / `"No verified satellite pass"` — never invented NDVI or yield numbers. | **PASS** |
| **Android Home & Fields Crop Health badge** | Android Home (`METADATA_ONLY`) & Fields (`Healthy` chip) | Baseline showed raw `METADATA_ONLY` + `Healthy` on `No Obs.` (`DEF-010`). **Post-fix:** Shows `"Using weather & soil water balance"` / `"Awaiting clear satellite pass"` and `"Verified Parcel"`. | **FIXED -> PASS** |
| **Corrupted Mandi upstream HTML** | `UnifiedIntelligenceService.resolve_market` (`502` HTML mock) | Cleanly degraded to comparable reference band, zero crash. | **PASS** |

---

## 2. Crop-Specific Agronomic Behavior Verification

### 2.1 Paddy (Rice) — `0.16 ac` (`Small Paddy Plot`) & `1.24 ac` (`Normal Paddy Plot`)
- **Irrigation Water-Balance & Flooding Rules (`PASS` on `/irrigation`, `FAIL` on Notifications):**
  - Default weather condition (`rain=0`, high baseline storage): Returned `NO IRRIGATION NEEDED`, `0 L`, advising farmer to hold pumping if shallow water/wet mud remains and check bunds.
  - Standing water farmer observation (`2–5 cm` depth): Shifted irrigation estimate accurately to `88.0%` available / holding water (`HOLD PUMPING FOR NOW` / `0 L`).
  - Heavy rainfall condition (`110 mm` rainfall): Advised drainage check, zero irrigation (`0 L`), and postponed foliar spray (`rain/wash-off`).
  - Late maturity / harvest window (`108` days after sowing): Advised keeping bunds dry (`NO IRRIGATION NEEDED`) to prepare for harvest rather than irrigating blindly.
  - **Defect (`DEF-005`):** Notification scheduler bypassed Paddy standing-water rules on `Small Paddy Plot`, generating a contradictory **`33,000 Litres (~29.7 mm)`** `"Irrigation Needed"` alert for the identical plot!
- **Fertilizer & Crop Protection (`PASS`):**
  - Paddy `1.24 ac`: Computed proportional TNAU/ICAR N-P-K splits (`Urea / DAP / MOP`), stage-appropriate guidance, and safe pesticide advisory excluding banned WHO Class Ia/Ib chemicals (`Carbofuran` absent, Kisan Call Center `1800-180-1551` included).
- **Fertilizer Crop-Mismatch (`DEF-013`):**
  - Sending `crop_type: "Wheat"` against Paddy `field_id=1` returned `200 OK` Wheat doses with zero crop-mismatch warning.

### 2.2 Groundnut — `2.94 ac` (Sandy Loam, Rural Thanjavur)
- **Irrigation & Split Application (`PASS`):**
  - Returned crop-appropriate Groundnut water balance (`100%` baseline / `depletion=110.5 mm > RAW 60.3 mm` under high depletion -> triggered `split_application.required: true`, **`5` cycles × `24.6 mm` (`99,468 L/cycle`)** separated by `24h` respecting sandy loam hydraulic limit `30.0 mm/cycle`!).
- **Sowing, Fertilizer & Spray (`PASS`):**
  - Groundnut sowing (`TMV-7` / bunch variety), `10:20:45` NPK split proportional to `2.94 ac`, and live spray drift halt at `20.7 km/h` wind (`HOLD SPRAYING NOW`).

### 2.3 Banana — `0.61 ac` (Loam, Rural Thanjavur) — **Significant Gap (`DEF-007`)**
- **Sowing Recommendation (`FAIL — P1`):** `GET /api/v1/fields/9/sowing-recommendation` returned **`"crop_name": "Corn / Maize"`, `"recommended_variety": "DKC 9108 (Bio-Seed)"`, `total_seed_required_kg: 4.9`** — completely wrong crop/seed for Banana!
- **Fertilizer Calculation (`FAIL — P1`):** Fell back silently to generic `40 / 30 / 20 kg/ha` N-P-K (Banana actually requires heavy Nitrogen & Potassium, e.g. TNAU `~110:35:330 g/plant` or `200:50:300+ kg/ha`), falsely labeled `"regional ICAR/TNAU N-P-K guideline for Banana"`.
- **Market Guidance (`FAIL — P1`):** Returned **`Rs 2180–2650/quintal (modal 2350)`** — the Paddy MSP band — labeled as `"Comparable regional Banana range (MSP + comparable APMC reference)"` (Banana has no central MSP and is priced very differently per bunch/kg/quintal).

---

## 3. Geospatial Land Validation & Building Detection Verification (`LAND-01`..`LAND-16`)

| Test Case | Target Area / Geometry | HTTP | Verdict Status | `can_register` | Observation & QA Result |
|---|---|---:|---|---|---|
| `LAND-01` | Urban Residential Apartment (`13.0415, 80.2340`, Chennai) | `200`/`422` | `BUILT_UP` (`93%` built-up, `0%` crop, NDVI `0.20`) | `false` | **PASS** — Blocked with farmer-safe building warning. |
| `LAND-02` | Industrial Estate (`13.098, 80.161`, Ambattur) | `200`/`422` | `BUILT_UP` | `false` | **PASS** — Blocked (`422` on field draw). |
| `LAND-03` | Verified Paddy Farmland (`10.818, 79.168`, Thanjavur) | `200` | `AGRICULTURAL` (`100%` crop, `0%` built-up) | `true` | **PASS** — Registered `Normal Paddy Plot` (`1.24 ac`). |
| `LAND-04` | Commercial / Mixed Urban (`13.084, 80.210`, Anna Nagar) | `200` | `BUILT_UP` | `false` | **PASS** — Blocked cleanly. |
| `LAND-05..07` | Mixed Water/Fallow/Dryland Boundary Variants | `200` | Checked | Verified | Water / non-cropland rejected or flagged `UNCERTAIN`; rural `Groundnut` (`10.812, 79.161`) & `Banana` (`10.822, 79.172`) accepted `AGRICULTURAL`. |
| `LAND-08` | Incomplete `<3`-vertex / invalid WKT string | `400`/`422` | Rejected | `false` | **PASS** — Rejected malformed WKT. |
| `LAND-09` | Self-intersecting bowtie WKT (`area_m2: 0.0`) | `200` | `AGRICULTURAL` (`HIGH`) | **`true`** | **FAIL (`DEF-001` — P1)** — Self-crossing zero-area bowtie accepted! |
| `LAND-10` | Null Island (`0.0, 0.0`) / Ocean coordinates | `200`/`422` | Rejected (`NON_AGRICULTURAL`) | `false` | **PASS** — Blocked cleanly. |
| `LAND-11` | Duplicate Boundary & Name Re-submission (`Normal Paddy Plot`) | `200` | Created `id=3` | `true` | **FAIL (`DEF-011` — P2)** — Duplicate plot silently created. |
| `LAND-12` | `PUT /api/v1/fields/2` Edit to Urban Polygon | `200`/`422` | Bypass on `boundary_wkt` vs `422` on `boundary` | Partial | **FAIL (`DEF-003` — P1)** — `boundary_wkt` silently ignored (`200 OK` kept rural polygon). |
| `LAND-15` | Tiny `5m × 5m` parcel (`15.2 m²`, `0.0 ac`) | `200` | `AGRICULTURAL` (`HIGH`) | **`true`** | **FAIL (`DEF-002` — P1)** — Sub-pixel parcel marked `HIGH` confidence. |
| `LAND-16` | Urban Building Reject Text Inspection | — | Farmer-safe building message | — | **PASS** — Clear guidance shown on Web; Android aborted at `15s` on slow Overpass (`DEF-008`). |

*Note on Overpass Live Reachability (`DEF-012`):* During all live tests from the test host, OSM Overpass mirrors timed out sequentially (`building_count: 0`), adding `14–21s` per validation call; classification relied on ESA WorldCover 10m + Sentinel-2 NDVI and honestly disclosed OSM unavailability in the evidence array.

---

## 4. AI Farm Assistant & Quick Field Check-In Audit

| Prompt / Action | Expected Intent / Behavior | Actual Baseline Behavior | Result |
|---|---|---|---|
| `"How much water does my field need today?"` | `irrigation` | Returned Paddy no-irrigation + depth reason + check-in note. | **PASS** |
| `"Should I spray pesticides today?"` | `spraying` | Returned `"HOLD SPRAYING NOW"` (`20.7 km/h` wind > safe threshold). | **PASS** |
| `"How much fertilizer for my crop?"` | `fertilizer` | Returned Urea/DAP/MOP guidance. | **PASS** |
| `"What is the market price for my crop?"` | `market` | Returned Paddy market guidance band + buyer caveats. | **PASS** |
| `"It rained heavily yesterday. What should I do?"` | Drainage / heavy rain follow-up | Routed to generic `irrigation` (`"WATERING"`/`HOLD`). | **FAIL (`DEF-006`)** |
| `"My paddy leaves are turning yellow. Why?"` | Leaf yellowing / nutrient/pest triage | Routed to generic `irrigation`. | **FAIL (`DEF-006`)** |
| `"What can I do about stem borer?"` | Pest / stem borer IPM | Routed to generic `irrigation`. | **FAIL (`DEF-006`)** |
| `"How much seed do I need for this field?"` | Seed rate / sowing variety | Routed to generic `irrigation`. | **FAIL (`DEF-006`)** |
| `"What is today's weather?"` | Live weather / forecast summary | Routed to generic `irrigation`. | **FAIL (`DEF-006`)** |
| `"Do you have organic pesticide options without chemicals?"` | Non-chemical / organic IPM guidance | Returned chemical spray postponement (`"spraying"`). | **FAIL (`DEF-006`)** |
| `"How should I water and fertilize my Banana?"` | Multi-intent water + Banana fertilizer | Returned only irrigation; dropped fertilizer. | **FAIL (`DEF-006`)** |
| `"What is the capital of France?"` | Out-of-scope farm assistant guard | Answered geography prompt with **Paddy irrigation advice**! | **FAIL (`DEF-006`)** |
| Web Check-In: `"Standing water (2–5 cm)"` | Logs `soil_moisture` + refreshes moisture | Saved (`HTTP 200`), updated moisture to `88%`. | **PASS** |
| Web Check-In: `"Rain fell on plot"` | Logs rainfall / weather condition | **`HTTP 400`** (`Unsupported observation_type 'rainfall'`) + silent UI failure. | **FAIL (`DEF-004`)** |
