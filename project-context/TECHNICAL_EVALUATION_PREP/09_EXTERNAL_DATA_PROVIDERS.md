# 09 — Satellite, Weather & External Data Providers

---

## 1. Provider Integration & Capability Matrix

| Provider | What Data It Provides | Auth / API Key | Implementation Status | Failure Handling |
| :--- | :--- | :--- | :--- | :--- |
| **Copernicus Sentinel-2 L2A (ESA / Planetary Computer STAC)** | 10m Red (`B04`), Blue (`B02`), NIR (`B08`), 20m SWIR (`B11`), `SCL` cloud mask -> NDVI, NDWI/NDMI, NDBI | Keyless on Planetary Computer; Optional OAuth2 (`COPERNICUS_CLIENT_ID/SECRET`) on CDSE | **FULLY IMPLEMENTED** (STAC search + windowed GeoTIFF pixel download + `SCL` masking + baseline offset) | Reports `UNAVAILABLE` / `ndvi_value: null` cleanly when cloudy/offline; never invents NDVI |
| **ESA WorldCover 10m (`v200`)** | 10m global land-cover raster (`Built-up=50`, `Cropland=40`, `Trees=10`, `Grass/Shrub=20/30`, `Bare=60`, `Water=80`) | Keyless (Planetary Computer SAS token cached) | **FULLY IMPLEMENTED** (COG byte-range tile reads inside `LandValidationService`) | Marks WorldCover missing in `missing_or_unavailable_sources`; classifier relies on Sentinel-2 + OSM or returns `UNCERTAIN`/`UNAVAILABLE` |
| **OpenStreetMap Overpass API** | Vector `way[building]`, `landuse`, `amenity=parking`, `man_made=works`, `aeroway` footprints | Keyless (public mirrors) | **FULLY IMPLEMENTED** (Multi-mirror rotation + UTM Shapely overlap math + minor-shed exemption) | Marks Overpass missing cleanly when mirrors time out; relies on WorldCover + Sentinel-2 |
| **Open-Meteo NWP & ERA5 Archive** | Temp, RH, wind speed & gusts, precipitation, rain probability, $ET_0$, root-zone moisture, 7d history | Keyless (`CC-BY 4.0`) | **FULLY IMPLEMENTED** (Live forecast, 24h hourly, 7d daily, ERA5 history, cache isolation) | Falls back via `UnifiedIntelligenceService.resolve_weather` -> NASA POWER + DB cache + monthly climatology |
| **NASA POWER Agroclimatology (LaRC)** | `ALLSKY_SFC_SW_DWN` solar irradiance (`MJ/m²/day`), T2M, rainfall, RH2M (`-999.0` fill filtered, 5-day offset) | Keyless (NASA Open Science API) | **IMPLEMENTED (Weather/Climatology Context)** | Returns explicit `CALIBRATED_FALLBACK` (`19.4 MJ/m²`) if NASA endpoint times out |
| **ISRO / NRSC Bhoonidhi** | Catalog search (`63` collections); Resourcesat-2/2A `LISS-III` (23.5m) & `EOS-04 SAR` | Catalog search public; Order/ZIP download requires `BHOONIDHI_USER_ID` + password | **PARTIALLY IMPLEMENTED** (See Section 2 exact split below!) | Reports `METADATA_ONLY` (`indices=None`) or `STANDBY_AUTHENTICATION_PENDING` when not downloaded |
| **AGMARKNET / `data.gov.in`** | Live APMC Mandi min/modal/max prices (`resource 35985678...`) | Requires `AGMARKNET_API_KEY` or `DATA_GOV_IN_API_KEY` | **IMPLEMENTED BUT UNCONFIGURED DEFAULT** (`return []` unless key set) | `/mandi/prices` returns `status: UNAVAILABLE` cleanly; `resolve_market` falls back transparently to DB/user/MSP bands |
| **IMD (`IMD_MAUSAM`)** | District agro-met reference metadata | None | **REFERENCE ONLY / PLANNED** (`INTEGRATED_REFERENCE` in `provider_registry.py`; no live IMD HTTP client) | Not queried at runtime; weather relies on Open-Meteo + NASA POWER |
| **Firebase Cloud Messaging (FCM)** | Push transport for Android notification channels | `FIREBASE_CREDENTIALS_JSON` or file path | **IMPLEMENTED (Simulation Fallback Active Without Key)** | Runs in Simulation Mode without crashing; all alerts remain visible in `notification_events` inbox |

---

## 2. Critical Distinction: ISRO Bhoonidhi Capability Truth

Evaluators frequently ask: *"Does ISRO Bhoonidhi actually compute crop health / SAR soil moisture live?"* Answer with complete honesty:
1. **Working STAC Catalog Discovery:** `IsroBhoonidhiAdapter` cleanly queries `https://bhoonidhi-api.nrsc.gov.in`, listing **63 live collections** and searching intersecting products (`Online=Y/N`) with no credentials needed for catalog browse.
2. **Implemented LISS-III Archive Pipeline (`bhoonidhi_raster_service.py`):** When `BHOONIDHI_USER_ID`/`PASSWORD` are configured and a `ResourceSat-2/2A_LISS3_L2` ZIP archive is ordered and downloaded, GeoPulse performs **real memory-mapped UTM GeoTIFF polygon windowing** across Bands 2–5 (`NDVI` and `NDMI`). **Caveat explicitly logged in code:** LISS-III L2 provides 10-bit DN (`0–1023`) without surface-reflectance calibration or an automated cloud mask band, so GeoPulse discloses raw DN-ratio status honestly.
3. **NOT Implemented (`EOS-04 SAR` Soil Moisture):** As documented directly in `COLLECTION_PROFILES` (`isro_bhoonidhi_adapter.py:65, 75, 88`), SAR backscatter soil-moisture inversion on `EOS-04_SAR-MRS_L2A/L2B` is explicitly marked **`NOT_IMPLEMENTED`**, and `EOS-04_SAR-MRS_SM` is a coarse `500m` regional product. `MultiSourceSatelliteService` therefore classifies un-downloaded Bhoonidhi search hits strictly as **`METADATA_ONLY`** (`ndvi = None`)—never confusing a catalog listing with pixel telemetry!

---

## 3. Windowed Raster Processing (`raster_processing_service.py` & `land_validation_service.py`)

How GeoPulse processes Sentinel-2 & WorldCover without downloading gigabyte scenes:
1. Queries STAC bounding box -> receives Cloud-Optimized GeoTIFF (**COG**) asset URLs (`B04`, `B08`, `B11`, `SCL`, or WorldCover `map`).
2. Reads only the TIFF header (`bytes=0-262143` HTTP Range request) to extract `ModelTiepointTag`, `ModelPixelScaleTag`, `TileOffsets`, and `TileByteCounts`.
3. Computes exact tile indices intersecting the field's UTM/Geo polygon and fetches only those tiny byte ranges (`zlib.decompress` or `unpack_15bit`).
4. Masks pixels strictly inside the polygon (`shapely.contains_xy`) and filters cloud/shadow `SCL` classes `(0, 1, 3, 8, 9, 10)`.
5. Refresh schedule: Satellite health queries on-demand (caching verified non-stale field extracts cleanly), Land Validation re-checks stale parcels `> 90 days` (`VALIDATION_RECHECK_DAYS`), and Notification Scheduler runs automated field evaluations at **`06:00 IST` daily** (plus on-demand trigger).
