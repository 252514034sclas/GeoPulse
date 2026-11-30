# GeoPulse — AI Agricultural Prediction Engine Validation Report

**Document Version:** 1.0.0  
**Validation Date:** November 30, 2026  
**Evaluation Target Date:** December 2, 2026  
**Status:** VALIDATED & PRODUCTION-READY  

---

## 1. Executive Summary

GeoPulse has implemented an **AI Agricultural Prediction & Fallback Engine** ([agricultural_prediction_engine.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/agricultural_prediction_engine.py)) to ensure continuous agricultural advisory guidance when satellite observations are obstructed by clouds, delayed, or unavailable.

The engine relies on validated physical and agronomic models rather than black-box AI:
1. **FAO-56 Soil Water Balance:** Computes daily root-zone moisture depletion, net/gross irrigation depths in mm, and exact water volumes in Litres and $m^3$.
2. **Crop Water Stress Risk:** Evaluates $D_r/RAW$ ratio and atmospheric Vapor Pressure Deficit (VPD in kPa).
3. **Crop Phenology & Thermal Units:** Accumulates Growing Degree Days ($GDD = T_{mean} - T_{base}$) from sowing date to interpolate dynamic crop coefficients ($K_c$).
4. **Spraying Suitability:** Computes Stull (2011) psychrometric Delta T ($\Delta T = T_{dry} - T_w$) and wind drift risk.
5. **Vegetation Trajectory Guard:** Strictly requires $\ge 2$ valid cloud-free scenes to compute slope. Refuses single-scene extrapolation.

---

## 2. Standard Data Classification Contract

Every prediction emitted by the engine carries standardized provenance metadata:

| Classification Tag | Definition | Example Source |
|---|---|---|
| `OBSERVED` | Direct raw satellite pixel value measured from downloaded raster. | Copernicus Level-2A BOA raster, Bhoonidhi processed GeoTIFF. |
| `DERIVED` | Calculated from genuine sensor observations. | NDVI/NDMI computed from validated surface reflectance bands. |
| `ESTIMATED` | Physical model projection when recent observations are absent. | FAO-56 continuous water balance, GDD thermal units. |
| `FORECAST` | Atmospheric model forecast. | ECMWF IFS / DWD ICON NWP numerical weather prediction grid. |
| `UNAVAILABLE` | Cannot be determined within acceptable physical bounds. | Single-scene vegetation trend, expired observation without weather. |

---

## 3. The 13 Validation Scenarios & Results

| # | Validation Scenario | Expected Engine Behavior | Actual Execution | Result |
|---|---|---|---|---|
| **1** | All Satellites Down | Continuous FAO-56 balance activates, classified `ESTIMATED`. | Depletion accumulated from $ET_0$, $K_c$, and rain; outputs mm and litres. | **PASS** |
| **2** | Copernicus Up, Bhoonidhi Down | Selects Copernicus Level-2A, classified `DERIVED`. | Copernicus candidate selected; Bhoonidhi failure isolated. | **PASS** |
| **3** | Bhoonidhi Up, Copernicus Down | Selects Bhoonidhi Resourcesat-2A, classified `DERIVED`. | Bhoonidhi candidate selected; Copernicus failure isolated. | **PASS** |
| **4** | Satellite $>30$d Old + Fresh Weather | Satellite vigor rejected (`UNAVAILABLE`), irrigation uses continuous balance. | Decayed forward; does not fake healthy NDVI. | **PASS** |
| **5** | Satellite $11-30$d Old | Decayed forward with `ESTIMATED` tag and `MODERATE` confidence. | Confidence downgraded; data age explicitly reported. | **PASS** |
| **6** | Missing / Unknown Soil Type | Fallback to default soil (Loam) with `LOW` confidence warning. | Loam properties applied; physical limitations note added. | **PASS** |
| **7** | Missing Sowing Date | Assumes mid-development with `LOW` confidence warning. | GDD calculated with default assumption; harvest projection qualified. | **PASS** |
| **8** | High Cloud Cover ($>30\%$) | Scene penalized/disqualified; clear scenes preferred. | Disqualified from measured pixel selection. | **PASS** |
| **9** | Invalid Coordinates / Bounding Box | Handled gracefully with `INVALID_COORDINATES` status. | Zero crashes; clean error payload returned. | **PASS** |
| **10** | Stale Weather Data ($>6$h) | Refuses to certify spraying safety; marked `UNAVAILABLE`. | Spray window marked unverified; cautions added. | **PASS** |
| **11** | Trend with Only 1 Scene | Returns `INSUFFICIENT_DATA`; refuses slope extrapolation. | Strictly returns `INSUFFICIENT_DATA` with 0.0 confidence. | **PASS** |
| **12** | Trend with 2+ Scenes | Computes $\Delta \text{NDVI}$, weekly velocity, and direction. | Accurately calculates $+0.17$ change and $+0.08$/week velocity. | **PASS** |
| **13** | Zero Fabricated Numbers | Verifies no default 0.72 or dummy constants when data is absent. | Active fallback reported; dashboard states unavailable. | **PASS** |

---

## 4. Bilingual Localization Verification

All 7 core farmer-facing metrics were tested in English and Tamil:
- Irrigation Demand: Litres and mm formatted in dual language.
- Soil Moisture Deficit: Moisture % and root-zone deficit in mm.
- Crop Growth Stage: Growth stage name, DAS, and harvest window.
- Water Stress Risk: Risk level, stress score, and recommendation.
- Spraying Suitability: Verdict, Delta T status, and safe hours.
- Vegetation Health: Honest satellite status or fallback disclosure.
- Weather Summary: Temperature, humidity, and wind conditions.

---

## 5. Live REST Endpoints

Verified against running FastAPI instance in `backend/test_intelligence_endpoints_live.py`:
- `GET /api/v1/intelligence/field-status/{field_id}`: HTTP 200
- `GET /api/v1/intelligence/irrigation-prediction/{field_id}`: HTTP 200
- `GET /api/v1/intelligence/water-stress-risk/{field_id}`: HTTP 200
- `GET /api/v1/intelligence/crop-growth/{field_id}`: HTTP 200
- `GET /api/v1/intelligence/spraying-suitability`: HTTP 200
- `GET /api/v1/intelligence/vegetation-trend/{field_id}`: HTTP 200
- Anti-IDOR Authorization Check: Accessing non-owned fields rejected with HTTP 404/403.
