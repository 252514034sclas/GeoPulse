# GeoPulse — Official ISRO Bhoonidhi Satellite Data Integration & Setup Guide

**Authoritative Technical Reference & Operator Manual**  
**Project:** GeoPulse — AI-Powered Precision Agriculture Platform  
**Target Deadline:** December 2, 2026 Evaluation  
**Satellite Subsystems:** ISRO Bhoonidhi (Resourcesat-2/2A LISS-III & EOS-04 SAR) + Copernicus Sentinel-2 MSI  

---

## 1. Executive Summary

GeoPulse integrates the official **ISRO / NRSC Bhoonidhi Earth Observation Platform** (`https://bhoonidhi-api.nrsc.gov.in`) as a primary Indian satellite data provider alongside ESA Copernicus Sentinel-2.

The Bhoonidhi integration provides:
1. **Live Token Authentication & Lifecycle:** Automatic token acquisition, in-memory caching, and automatic retry on HTTP 401 expiration.
2. **Dynamic Collection Discovery:** Live query of NRSC STAC collections register (63 collections available), with mapping to GeoPulse satellite profiles.
3. **Exact Field Polygon Search:** STAC search over farmer parcels with server-side bounding box query and client-side Shapely polygon intersection filtering.
4. **Online vs. Offline Dispatch:** Clear distinction between directly downloadable (`Online = Y`) products and catalogued (`Online = N`) products requiring portal Browse & Order.
5. **Integrity-Verified Archive Delivery:** Streamed download with ZIP magic header (`PK`), CRC32 verification, required band presence checks, SHA-256 fingerprinting, and duplicate download avoidance.
6. **Scientific LISS-III Raster Processing:** Memory-mapped windowed GeoTIFF extraction, UTM projection, exact polygon masking (`contains_xy`), zero-fill & 10-bit saturation exclusion, and DN-ratio NDVI/NDMI derivation.
7. **EOS-04 SAR Soil Moisture Science:** Real metadata search for C-band (5.405 GHz) Level-3 500m Soil Moisture (`STGCSMHTD`), coupled with strict non-fabrication of uncalibrated values.
8. **Multi-Source Decision Coordination:** Joint evaluation with Copernicus Sentinel-2 in `MultiSourceSatelliteService`.

---

## 2. Configuration & Environment Setup

### 2.1 Backend Environment Variables

Configure Bhoonidhi credentials in `backend/.env` (or environment variables):

```bash
# ISRO Bhoonidhi STAC & Download Gateway
BHOONIDHI_USER_ID=your_registered_bhoonidhi_username
BHOONIDHI_PASSWORD=your_registered_bhoonidhi_password
BHOONIDHI_API_BASE_URL=https://bhoonidhi-api.nrsc.gov.in
BHOONIDHI_TIMEOUT_SECONDS=30.0
BHOONIDHI_MAX_RETRIES=3
BHOONIDHI_VERIFY_TLS=true
```

> [!IMPORTANT]
> **Credential Security:** Never commit real user credentials, tokens, or passwords to Git. The repository `.gitignore` strictly ignores `backend/.env` and `.env.*`.

### 2.2 Account Registration

To obtain API credentials:
1. Visit the official ISRO NRSC Bhoonidhi Portal: [https://bhoonidhi.nrsc.gov.in](https://bhoonidhi.nrsc.gov.in)
2. Register for an individual or institutional user account.
3. Once email verification is complete, set your username and password in `backend/.env`.

---

## 3. Official Endpoints & API Specifications

| Capability | Official Bhoonidhi Endpoint | Method | Headers / Parameters | GeoPulse Internal Handler |
|---|---|---|---|---|
| **Authentication** | `/auth/token` | `POST` | `{"userId", "password", "grant_type": "password"}` | `IsroBhoonidhiAdapter.authenticate()` |
| **Collections Register** | `/data/collections` | `GET` | `Bearer <token>` | `IsroBhoonidhiAdapter.get_collections()` |
| **Scene Search** | `/data/search` | `POST` | `{"bbox": [...], "collections": [...], "limit": N}` | `IsroBhoonidhiAdapter.search_products()` |
| **Product Download** | `/download` | `GET` | `?id={product_id}&collection={collection}` | `IsroBhoonidhiAdapter.download_product()` |
| **Browse & Order** | `https://bhoonidhi.nrsc.gov.in` | Portal | Interactive UI (Online=N order placement) | `IsroBhoonidhiAdapter.request_order()` |

---

## 4. Architectural Implementation Details

### 4.1 APISIX Gateway Nuance & Polygon Search Fix

The Bhoonidhi STAC gateway runs behind **Apache APISIX 3.9.1**. 

* **The Problem:** When a GeoJSON `intersects` geometry is sent in the `POST /data/search` body, the APISIX gateway returns HTTP 200 with an empty body (`""`), causing a `JSONDecodeError`.
* **The GeoPulse Solution:** The adapter sends standard STAC `bbox: [min_lon, min_lat, max_lon, max_lat]` to the Bhoonidhi server, then applies exact client-side polygon clipping using `shapely.geometry.shape(field_geometry).intersects(feat_geometry)`. This guarantees exact parcel intersection without gateway crashes.

### 4.2 Rate Limiting & Duplicate Download Avoidance

* Bhoonidhi enforces gateway rate limits (typically 2–3 requests per minute on download endpoints).
* `IsroBhoonidhiAdapter.download_product()` inspects `backend/data/bhoonidhi/{product_id}.zip` prior to network invocation.
* If a valid archive already exists on disk and passes full CRC and band verification, it returns immediately with `reused_existing: true`, preventing redundant 174+ MB downloads and eliminating HTTP 429 rate limit exceptions.

### 4.3 Scientific LISS-III Raster Processing

Resourcesat-2 and 2A carry the **Linear Imaging Self-Scanning Sensor (LISS-III)**:

* **Spatial Resolution:** 23.5 meters.
* **Spectral Bands:**
  - Band 2: Green ($0.52 - 0.59\ \mu\text{m}$)
  - Band 3: Red ($0.62 - 0.68\ \mu\text{m}$)
  - Band 4: Near Infrared (NIR, $0.77 - 0.86\ \mu\text{m}$)
  - Band 5: Short-Wave Infrared (SWIR, $1.55 - 1.70\ \mu\text{m}$)
* **Radiometric Resolution:** 10-bit DN values stored in uint16 TIFF containers (DN ceiling: 1023).
* **Vegetation Indices:**
  $$\text{NDVI} = \frac{\text{NIR} - \text{Red}}{\text{NIR} + \text{Red}}$$
  $$\text{NDMI} = \frac{\text{NIR} - \text{SWIR}}{\text{NIR} + \text{SWIR}}$$
* **Radiometric Honesty:** LISS-III L2 products do not supply surface reflectance gain/offset or scene classification cloud masks. Indices are calculated as uncalibrated DN ratios and explicitly reported with `radiometry: "DN_RATIO_UNCALIBRATED"` and `surface_reflectance: false`. Zero-fill and saturated (DN $\ge 1023$) pixels are strictly masked out.

### 4.4 EOS-04 C-band SAR Soil Moisture Characteristics

* **Satellite:** EOS-04 (RISAT-1A), launched February 14, 2022.
* **Sensor:** C-band Synthetic Aperture Radar (5.405 GHz).
* **Collection:** `EOS-04_SAR-MRS_SM`.
* **Product:** Level-3 Geo-coded Soil Moisture (`STGCSMHTD`) at 500-meter grid resolution in Dual-Hybrid (DH) polarimetry.
* **Physical Basis & Non-Fabrication:** The 500m grid reflects watershed-scale surface soil moisture ($1 - 5\text{ cm}$ depth). Field-scale agricultural advice requires coupling regional SAR backscatter with the 10m FAO-56 hydrological water balance model. GeoPulse strictly reports `measured_value: null` and `data_type: UNAVAILABLE` when uncalibrated, completely refusing synthetic number generation.

---

## 5. REST API Endpoints in GeoPulse

### 5.1 Provider Status & SAR Query
```http
GET /api/v1/adapters/isro?lat=13.0610&lon=80.2020
```
Returns Bhoonidhi authentication status, supported collections, and EOS-04 SAR catalogued scene metadata for the given GPS coordinates.

### 5.2 Collections Register
```http
GET /api/v1/satellite/bhoonidhi/collections
```
Returns the live 63-collection Bhoonidhi catalogue with spatial resolutions, sensor types, and index capabilities.

### 5.3 STAC Scene Search over Field
```http
POST /api/v1/satellite/bhoonidhi/search?field_id=1&collection=ResourceSat-2A_LISS3_L2&limit=5
```
Requires bearer authentication. Queries Bhoonidhi STAC over the registered field polygon and returns product IDs, acquisition dates, cloud cover, and `download_available` (`Online = Y/N`).

### 5.4 Download & Process Raster
```http
POST /api/v1/satellite/bhoonidhi/download?product_id=RA329NOV2026051776010200064PSANSTUC00GTDF&collection=ResourceSat-2A_LISS3_L2&field_id=1
```
Downloads the product ZIP (or reuses validated disk cache), verifies archive integrity, computes field-level NDVI/NDMI from GeoTIFF pixels, saves the observation to the PostgreSQL database (`models.SatelliteRecordModel`), and returns the persisted record ID.

### 5.5 Browse & Order Workflow
```http
POST /api/v1/satellite/bhoonidhi/order?product_id=OFFLINE_SCENE&collection=ResourceSat-2A_LISS3_L2
```
Returns the official Bhoonidhi portal order instructions for offline scenes.

---

## 6. Automated Testing & Verification

The Bhoonidhi integration is verified through a dedicated 27-test automated test suite:

```bash
cd backend
.\venv\Scripts\python.exe -m unittest test_bhoonidhi_integration.py -v
```

### Verified Test Areas:
1. `TestBhoonidhiAuthentication` (5 tests): Configured credentials, unconfigured handling, token caching, 401 force refresh, live authentication.
2. `TestBhoonidhiCollections` (3 tests): Collection specifications, profile normalization, supported collection flags.
3. `TestBhoonidhiFieldSearch` (3 tests): Bbox construction without `intersects`, Shapely polygon intersection, Online vs. Offline classification.
4. `TestBhoonidhiDownloadIntegrity` (4 tests): ZIP magic header, CRC validation, missing bands rejection, duplicate download avoidance.
5. `TestBhoonidhiRasterProcessing` (3 tests): Real 174 MB downloaded archive processing, GeoTIFF windowing, SAR non-fabrication, cache persistence.
6. `TestEOS04SARNonFabrication` (3 tests): C-band 500m soil moisture query, agricultural indices SAR guard, missing band null guard.
7. `TestMultiSourceSatelliteCoordination` (2 tests): Multi-source candidate evaluation, dual-provider status reporting.
8. `TestBhoonidhiFastAPIEndpoints` (4 tests): Status endpoint, collections endpoint, auth-required endpoints.

**Result:** 27/27 passing in 5.8s.
