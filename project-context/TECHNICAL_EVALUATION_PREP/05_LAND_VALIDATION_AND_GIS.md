# 05 — Agricultural Land Validation & Building Detection (`LandValidationService`)

---

## 1. Why This Feature Matters (Core Evaluation Requirement)

GeoPulse must **not** treat houses, apartments, factories, commercial plots, or parking lots as farmland. Accepting a building polygon and outputting *"Apply 55 kg Urea and 40,000 L irrigation water"* destroys agricultural credibility. Conversely, rejecting a real farm merely because it has a tiny borewell pumphouse, cattle shed, perimeter hedgerow trees, or farm track would hurt real farmers.

---

## 2. Multi-Source Geospatial Evidence Pipeline ([`land_validation_service.py`](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/land_validation_service.py))

When `LandValidationService.validate_parcel(boundary_wkt, latitude, longitude, area_acres)` runs:
1. **Polygon Normalization:** If only `(lat, lon)` + `area_acres` are sent (bypass check on `POST /api/v1/fields`), `_synthesize_polygon_around_point` builds a symmetric geodesic bounding polygon around the point (`1600 m²` to `400,000 m²`). Exact UTM projection zone is computed dynamically via `utm_zone_for_lon`.
2. **Parallel Provider Query (`ThreadPoolExecutor(max_workers=3)`):**
   - **Source 1 — OpenStreetMap Overpass API (`_fetch_osm_evidence`, lines 186–302):**
     - Queries rotating mirrors (`OVERPASS_API_URL`, `maps.mail.ru`, `overpass-api.de`, `overpass.kumi.systems`) for `way[building]`, `way[landuse]`, `way[amenity]`, `way[man_made=works]`, and `way[aeroway]` within parcel bbox (`+0.0001°` pad).
     - Intersects each footprint against `poly_utm` using Shapely (`unary_union`) to avoid double-counting overlapping polygons.
     - **Minor Farm Structure Exemption:** A building is classified as **minor farm infrastructure** (`minor_farm_polys`)—and excluded from `major_building_coverage_pct`—when:
       - `building` tag is in `MINOR_FARM_BUILDING_TAGS` (`shed`, `barn`, `farm_auxiliary`, `greenhouse`, `hut`, `cowshed`, `sty`, `storage_tank`, `stable`) AND footprint area `< 220 m²`, **OR**
       - Footprint area `< 120 m²` inside a farm parcel `>= 1000 m²` (covers rural pump houses / watchman huts missing specific OSM subtags).
     - Non-agricultural OSM areas include `NON_AGRI_LANDUSE_VALUES` (`residential`, `commercial`, `industrial`, `retail`, `construction`, `railway`, `garages`, `institutional`, `education`, `military`) and `NON_AGRI_AMENITY_VALUES` (`parking`, `fuel`, `school`, `hospital`, `college`, `university`, `marketplace`, `bus_station`).
   - **Source 2 — ESA WorldCover 10m COG (`_fetch_worldcover_evidence`, lines 305–406):**
     - Searches Microsoft Planetary Computer `esa-worldcover` STAC, signs asset URL using cached SAS token (`_get_cached_sas_token`), reads COG header + byte-range tiles intersecting the polygon (capped safely at `2×2` tiles max for huge areas), masks pixels with `shapely.contains_xy`, and aggregates `%` of:
       - `50`: Built-up
       - `40`: Cropland
       - `10`: Trees
       - `20, 30, 90, 95, 100`: Shrub/Grass/Wetland
       - `60`: Bare Soil
       - `80`: Permanent Water
   - **Source 3 — Copernicus Sentinel-2 L2A Multispectral (`_fetch_sentinel_surface_evidence`, lines 409–547):**
     - Searches recent 45-day STAC scenes (`B04` Red, `B08` NIR, `B11` SWIR, `SCL` 20m cloud layer).
     - Computes cloud % over the exact polygon from `SCL` (`SENTINEL_CLOUD_SCL_CLASSES = (0,1,3,8,9,10)`). Skips scenes `> 50%` cloudy cleanly (reporting `cloud_only=True` if all recent passes were cloudy).
     - Calculates mean `NDVI = (NIR - Red)/(NIR + Red)`, built-up index `NDBI = (SWIR - NIR)/(SWIR + NIR)`, `vegetated_pixel_pct` (`NDVI >= 0.28`), and `impervious_spectral_pct` (`NDBI > 0.0` AND `NDVI < 0.25`).

---

## 3. All 5 Classification Outcomes & Exact Rules (`classify_evidence`, lines 550–920)

| Outcome | Trigger Condition (Calibrated Thresholds) | Registration Allowed? | Score & Confidence | User Action / System Behavior |
| :--- | :--- | :--- | :--- | :--- |
| **`UNAVAILABLE`** | `not osm_ok and not wc_ok and not s2_ok` | **No (Blocked 422)** | `score = None`, `LOW` | Explains external verification services are unreachable; provides Retry option cleanly; never fakes valid status. |
| **`BUILT_UP`** | Any of:<br>1. `major_b_cov_pct >= 25%` OR (`non_agri_osm_pct >= 45%` & `wc_crop < 25%` & `agri_osm_pct < 20%`)<br>2. `wc_built >= 45%` & `wc_crop < 20%` & `(mean_ndvi is None or mean_ndvi < 0.35)`<br>3. `major_b_cov_pct >= 15%` & `wc_built >= 25%` & `wc_crop < 25%`<br>4. `(major_b_cov_pct >= 15% or non_agri_osm_pct >= 25%)` & `mean_ndbi > 0.0` & `mean_ndvi < 0.22`<br>5. WorldCover unavailable fallback: `s2_imp_pct >= 65%` & `mean_ndbi > 0.05` & `mean_ndvi < 0.18` | **No (Blocked 422 `LAND_BUILT_UP`)** | `0.0–0.30`, `HIGH` (`>=2` corroborating sources or `wc_built >= 70%` or `major_b_cov_pct >= 40%`) / `MODERATE` | Displays mandatory bilingual alert: *"⚠️ This doesn't appear to be agricultural land..."* and blocks parcel registration. |
| **`MIXED`** | Substantial farmland (`wc_crop >= 25%` OR combined green `>= 35%` OR `agri_osm_pct >= 25%` OR `mean_ndvi >= 0.30`) **AND** substantial built-up (`5% <= major_b_cov_pct < 25%` OR `20% <= non_agri_osm_pct < 45%` OR `15% <= wc_built < 45%`) | **No (Blocked 422 `LAND_MIXED`)** | `0.25–0.65`, `MODERATE` | Advises farmer to clear/redraw boundary strictly around the cultivated crop portion only. |
| **`AGRICULTURAL`** | `major_b_cov_pct < 5%` AND `non_agri_osm_pct < 20%` AND `wc_built < 15%` **AND** positive farmland (`wc_crop >= 30%`, OR crop+tree+grass `>= 65%` & water `< 40%`, OR `agri_osm_pct >= 50%`, OR S2 `mean_ndvi >= 0.30` & `s2_veg_pct >= 50%` & `s2_imp_pct < 20%`, OR dry fallow `wc_crop >= 20%` & crop+bare+grass+tree `>= 75%` & `wc_built < 10%`) | **Yes (`HTTP 200`)** | `0.68–0.98`, `HIGH` / `MODERATE` | Permits saving parcel and unlocks FAO-56, NPK, satellite, and AI features. Minor farm sheds `< 5%` remain valid. |
| **`UNCERTAIN`** | Remainder: cloudy passes, `wc_bare >= 50%` without cropland, `wc_water >= 50%`, micro-plots `< 300 m²`, or built-up zones with heavy tree cover (`mean_ndvi >= 0.35`) lacking OSM confirmation | **No (Blocked 422 `LAND_UNCERTAIN`)** | `>= 0.15` (if WC ok) else `None`, `LOW` | Does **not** falsely call it a building; asks farmer to retry, adjust boundaries, or wait for clear sky. |

---

## 4. Anti-Bypass Enforcement & Downstream Guard

1. **Zero Client-Side Bypass (`main.py`):** Validation runs server-side inside `_enforce_parcel_validation` across:
   - `POST /api/v1/fields/draw`
   - `POST /api/v1/fields` (even point-only fields synthesize a polygon around `lat, lon` and run validation!)
   - `PUT /api/v1/fields/{field_id}` (whenever `boundary`, `latitude`, or `longitude` changes!)
   - Unowned `field_id` on `/validate-land` endpoints triggers `HTTP 403 Forbidden`.
2. **Legacy / Existing Field Suitability Gate (`ensure_field_validated_for_analysis`, lines 1076–1123):**
   - Automatically audits existing DB fields (`status in (None, "UNCERTAIN", "UNAVAILABLE")` or validation older than `VALIDATION_RECHECK_DAYS = 90`).
   - **Never deletes a farmer's saved parcel.** Instead, flags built-up/mixed parcels as `status = "Review Needed"` and sets `suitability_blocked = True` across:
     - `UnifiedIntelligenceService.resolve_irrigation`, `resolve_fertilizer`, `resolve_yield`, `build_unified_field_advisory`
     - `/api/v1/satellite/health/{id}`, `/history/{id}`, `/fields/{id}/satellite-live`, `/satellite/multi-source/{id}`
     - `/api/v1/fields/{id}/sowing-recommendation`
   - Observed live during verification (`test_live_endpoints_p0_verification.py`): legacy Field `222` (at Thanjavur urban coordinates) was automatically re-audited -> flagged `Restricted (BUILT_UP)`, returning `ndvi_value: None` and `0.0 kg` seed / `0.0 L` water cleanly without crashing.

---

## 5. Observed Real Satellite Verification Examples (`task-22014`, `task-22035`)

| Test Parcel | Coordinates | Real Output Status | Observed Metrics | Real Sources & Date |
| :--- | :--- | :--- | :--- | :--- |
| **Thanjavur Paddy (Accepted Farmland)** | `79.1635..79.1665 E`, `10.8145..10.8165 N` | **`AGRICULTURAL` (`HIGH`)**, score `0.98` | `cropland: 100.0%`, `built_up: 0.0%`, `NDVI: 0.843`, `NDBI: -0.393` | ESA WorldCover 10m + Sentinel-2 L2A (`2026-11-30`) |
| **Thanjavur Edge B (Valid Farmland + 6% Edge Road)** | `79.1520..79.1570 E`, `10.8040..10.8080 N` | **`AGRICULTURAL` (`HIGH`)**, score `0.84` | `cropland: 77.78%`, `built_up: 6.01%`, `NDVI: 0.397`, `NDBI: -0.169` | Overpass (`kumi.systems`) + WorldCover 10m + Sentinel-2 (`2026-11-20`) |
| **Chennai T-Nagar (Rejected Urban Building)** | `80.2325..80.2345 E`, `13.0390..13.0410 N` | **`BUILT_UP` (`HIGH`)**, score `0.17` | `built_up: 82.81%`, `cropland: 0.0%`, `NDVI: 0.227`, `NDBI: 0.002` | ESA WorldCover 10m + Sentinel-2 L2A (`2026-11-20`) |
| **Thanjavur Fringe Mix-3 (Rejected Mixed)** | `79.1460..79.1520 E`, `10.7950..10.8000 N` | **`MIXED` (`MODERATE`)**, score `0.28` | `built_up: 20.53%`, `cropland: 27.92%`, `NDVI: 0.467`, `NDBI: -0.15` | Overpass (`kumi.systems`) + WorldCover 10m + Sentinel-2 (`2026-11-20`) |
| **Chennai Guindy Industrial (Tree-Shaded Edge)** | `80.2070..80.2110 E`, `13.0085..13.0115 N` | **`UNCERTAIN` (`LOW`, Blocked)**, score `0.15` | `built_up: 69.85%`, `cropland: 0.0%`, `NDVI: 0.40`, `NDBI: -0.033` | WorldCover 10m + Sentinel-2 (`2026-12-02`) *(OSM timed out)* |

---

## 6. Known Limitations of This Approach
1. **10m Pixel Resolution:** Sentinel-2 (10m–20m) and WorldCover (10m) cannot reliably isolate detached rural houses or tiny plots `< 100–300 m²` when OpenStreetMap lacks footprints.
2. **Incomplete Rural OSM Mapping & Public Mirror Rate Limits:** Public Overpass mirrors occasionally time out during burst queries, and Indian villages often have zero mapped `way[building]` polygons; GeoPulse handles this transparently via `missing_or_unavailable_sources`.
3. **Tree-Canopy Urban Parcels:** Industrial estates or residential villas shaded by dense avenue trees (`mean_ndvi >= 0.35`, `cropland == 0%`) fall into `UNCERTAIN` when OSM times out—still safely blocked from farm registration, though not explicitly labeled `BUILT_UP`.
4. **WorldCover Static Temporal Baseline:** ESA WorldCover `v200` reflects a baseline land-cover epoch, meaning newly constructed subdivisions on former farmland require Sentinel-2 NDBI/NDVI or fresh OSM footprints to catch recent concrete expansion.
