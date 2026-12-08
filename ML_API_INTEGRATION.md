# GeoPulse ML — Backend, Android & Web API Integration (`ML_API_INTEGRATION.md`)

---

## 1. FastAPI Endpoints (`backend/main.py`)

| Endpoint | Auth | Service / ML Call | Purpose & Guardrails |
|---|---|---|---|
| `GET /api/v1/ml/registry` | Public | `ml_inference_service.get_registry_overview()` | Exposes JSON Model Cards, sample counts, held-out test metrics, promotion tiers, and live runtime `inference_monitor.snapshot()` counters (no secrets/tokens). |
| `GET /api/v1/intelligence/crop-recommendation` | `get_current_user_strict` | `ml_inference_service.predict_crop_suitability(...)` | Ranks `Cotton`, `Groundnut`, `Rice`, `Sugarcane`, `Wheat` from NASA POWER/ICRISAT climate + optional parcel soil texture and latest `soil_test_npk` `FarmerObservationModel`; flags `OUT_OF_REGION_PROVISIONAL` / `fallback_used=True` outside `6–38°N, 68–98°E`. |
| `GET /api/v1/intelligence/weather-risks` | `get_current_user_strict` | `ml_inference_service.predict_agro_weather_risks(...)` | Returns calibrated probabilities + validation-optimal flags for `heavy_rain_48h_risk`, `heat_stress_48h_risk`, `dry_spell_7d_risk`, `sowing_14d_moisture_adequacy`, and `next_day_spray_window_suitability`. |
| `GET /api/v1/fields/{field_id}/sowing-recommendation` | `get_current_user_strict` + Land Gate | `SeedSowingEngine.get_recommendation(...)` + `predict_agro_weather_risks(...)` | Preserves `LandValidationService` suitability lock and attaches `ml_sowing_adequacy` (`sowing_14d_moisture_adequacy`). |
| `GET /api/v1/intelligence/yield-estimate/{field_id}` | `get_current_user_strict` | `UnifiedIntelligenceService.resolve_yield(...)` -> `ml_inference_service.predict_yield(...)` | Attaches regional ML expected yield, 90% conformal `per_ha_low`–`per_ha_high`, `reference_district`, and `conformal_90_halfwidth_t_ha` alongside 3-tier `MODEL_ESTIMATED` scenarios. |
| `GET /api/v1/intelligence/market-guidance` | `get_current_user_optional` | `UnifiedIntelligenceService.resolve_market(...)` -> `ml_inference_service.predict_market_7d(...)` | Attaches `ml_prediction` (or `ml_guidance.ml_prediction`) with `predicted_modal_price_7d_inr_qtl`, 90% conformal range (`forecast_low_7d`–`forecast_high_7d`), `predicted_direction_7d`, and disclaimer. |
| `GET /api/v1/intelligence/unified/{field_id}` & `POST /agronomist-ask` | `get_current_user_strict` | `UnifiedIntelligenceService.build_unified_field_advisory(...)` | Hydrates `variables.soil_moisture.ml_moisture_horizon` (`t+1d` / `t+3d` AWC% & `m³/m³`) and top-level `ml_intelligence` (`crop_suitability`, `weather_risks`, `soil_moisture_horizon`, `vegetation_anomaly`, `scientific_constraints_enforced`). |

---

## 2. Web Frontend Integration (`GeoPulse-Web`, React + TypeScript)
- **`web/src/types/api.ts`:**
  - Extended `MarketGuidancePayload` with optional `ml_prediction` (`predicted_direction_7d`, `forecast_low_7d`, `forecast_high_7d`, `predicted_modal_price_7d_inr_qtl`, `disclaimer`, `fallback_used`).
  - Extended `UnifiedIntelligenceResponse` with optional `ml_intelligence` (`crop_suitability`, `weather_risks`, `soil_moisture_horizon`, `scientific_constraints_enforced`).
- **`web/src/pages/SatelliteYieldPage.tsx`:** Displays the green regional climate yield banner (`ml_prediction.ml_used && !ml_prediction.fallback_used`) showing `reference_district.dist_name (state_name)` and `±conformal_90_halfwidth_t_ha t/ha` expected range.
- **`web/src/pages/NutritionMarketPage.tsx`:** Displays the `7-Day Outlook` prediction banner with `predicted_direction_7d`, INR range (`forecast_low_7d`–`forecast_high_7d`), and explicit market non-guarantee disclaimer.
- **`web/src/pages/AdvisoryPage.tsx`:** Renders the unified `ml_intelligence` summary panel when available (`crop_suitability.top_recommendation`, `soil_moisture_horizon` `predicted_t1d_awc_pct -> predicted_t3d_awc_pct`, `heavy_rain_48h_risk`, `heat_stress_48h_risk`).

---

## 3. Android Frontend Integration (`com.geopulse.app`, Kotlin + Jetpack Compose)
- **`NetworkModels.kt`:**
  - Added `@SerializedName("ml_prediction") val mlPrediction: Map<String, Any>? = null` to market response models.
  - Added `@SerializedName("ml_intelligence") val mlIntelligence: Map<String, Any>? = null` to `UnifiedIntelligenceResponse`.
- **`GeoPulseApiService.kt` & `GeoPulseRepository.kt`:**
  - Added `suspend fun getCropRecommendation(fieldId: Int)` -> `/api/v1/intelligence/crop-recommendation`.
  - Added `suspend fun getWeatherRisks(fieldId: Int)` -> `/api/v1/intelligence/weather-risks`.
- **`GeoComponents.kt`:**
  - Renders bilingual English/Tamil crop suitability summary (`aiBrief.mlIntelligence["crop_suitability"]`) in the Advisory view (`L3573–L3584`).
  - Renders bilingual 7-day mandi price range & direction (`g.mlPrediction`) in the Market Guidance view (`L3757–L3766`) while preserving all fallback disclaimers and source classification badges (`MODEL_ESTIMATED`, `AI_INFERRED`, `NWP FORECAST`).
