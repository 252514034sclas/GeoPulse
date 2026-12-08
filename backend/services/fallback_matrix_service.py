"""
Task 1: Centralized Engine-Wide Fallback Matrix Service.

Covers ALL 17 registered ML model cards AND all non-ML scientific / heuristic engines
in GeoPulse, encoding every engine's 8 required dimensions dynamically in backend code
and exposing `GET /api/v1/intelligence/fallback-matrix`.
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List

_REGISTRY_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "ml",
    "registry",
)


def _load_card(model_name: str) -> Dict[str, Any]:
    path = os.path.join(_REGISTRY_DIR, f"{model_name}.json")
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


_FALLBACK_MATRIX_SPECS: List[Dict[str, Any]] = [
    {
        "engine_id": "crop_suitability",
        "engine_name": "Regional Crop Suitability Engine",
        "primary_ml_model": "crop_suitability_classifier",
        "primary_real_world_source": "ICRISAT District Climate Regimes (1990-2017) + NASA POWER Agroclimatology + Parcel Soil/NPK",
        "alternative_real_world_sources": ["Open-Meteo Current Climate Context", "Farmer Soil Health Card NPK Observation"],
        "historical_regional_fallback": "Nearest Indian climate district regime weighted by distance + ICAR/TNAU seasonal crop catalog",
        "scientific_calculation_fallback": "USDA soil-texture hydrological bonus (Black Cotton/Sandy Loam Groundnut/Clay Loam Rice) + low-N legume adjustment",
        "safe_farmer_output_when_unavailable": "Ranked Kharif/Rabi crops with explicit OUT_OF_TRAINING_ENVELOPE disclosure if >2.5 deg away",
        "data_freshness_and_confidence": "Historical multi-decade climate regime (~MOD/LOW); never claims real-time plot soil fertility",
        "prediction_prevention_conditions": ["Non-agricultural / built-up parcel blocked by LandValidationService gate"],
    },
    {
        "engine_id": "crop_yield_outlook",
        "engine_name": "Crop Yield Scenario & Harvest Outlook",
        "primary_ml_model": "crop_yield_regressor",
        "primary_real_world_source": "Farmer Prior Yield Observation + Sentinel-2 NDVI + ICRISAT/NASA POWER District Yield Model (with 90% Conformal Interval)",
        "alternative_real_world_sources": ["NASA POWER Seasonal Climate", "GDD Crop Growth Stage since sowing_date"],
        "historical_regional_fallback": "ICAR / TNAU Cauvery & All-India Crop Yield Benchmark Bands (Rice, Cotton, Wheat, Sugarcane, Groundnut, Maize, Soybean)",
        "scientific_calculation_fallback": "NDVI-vigor scenario multiplier (0.78–1.05) on benchmark per-ha ranges × actual geodesic parcel hectares",
        "safe_farmer_output_when_unavailable": "Regional ICAR/TNAU per-hectare range only; suppresses bulk tonnage if parcel area <= 0",
        "data_freshness_and_confidence": "Scenario benchmark (MODERATE/LOW), never claimed as measured harvest weight",
        "prediction_prevention_conditions": ["LandValidationStatus != AGRICULTURAL", "Area <= 0 suppresses total field tonnes"],
    },
    {
        "engine_id": "soil_moisture_t1",
        "engine_name": "Root-Zone Soil Moisture (Current & t+1d)",
        "primary_ml_model": "soil_moisture_root_t1_regressor",
        "primary_real_world_source": "In-field Soil Sensor (soil_sensor) + Open-Meteo 0-28cm Root-Zone NWP + ERA5-Land Soil Moisture t+1d Model",
        "alternative_real_world_sources": ["Farmer Feel-Check Observation (soil_moisture)", "Recent <=7d Validated DB Moisture Record"],
        "historical_regional_fallback": "Sentinel-2 NDMI Leaf Hydration Proxy (explicitly tagged AI_INFERRED canopy proxy, NOT soil probe)",
        "scientific_calculation_fallback": "Soil-texture hydraulic profile (USDA theta_FC, theta_WP, AWC) + crop hydrology Tier 5 baseline",
        "safe_farmer_output_when_unavailable": "Provisional baseline moisture + hand feel-test instruction 10cm deep before pumping",
        "data_freshness_and_confidence": "Tier 1 HIGH (probe), Tier 2-3 MODERATE/LOW, Tier 4-5 LOW/VERY_LOW",
        "prediction_prevention_conditions": ["Never mislabels NDMI or Tier 5 baseline as a physical sensor probe"],
    },
    {
        "engine_id": "soil_moisture_t3",
        "engine_name": "Root-Zone Soil Moisture (t+3d Outlook)",
        "primary_ml_model": "soil_moisture_root_t3_regressor",
        "primary_real_world_source": "Open-Meteo NWP + FAO-56 Daily Water Balance Depletion Projection",
        "alternative_real_world_sources": ["ERA5-Land t+1d Soil Moisture Model", "Current FAO-56 Soil Water Balance"],
        "historical_regional_fallback": "ERA5-Land 12-Hub Nearest Reanalysis Historical Soil Moisture Curve",
        "scientific_calculation_fallback": "FAO-56 deterministic Dr(t+3) = Dr(t) + 3*ETc - Reff (using soil TAW & RAW thresholds)",
        "safe_farmer_output_when_unavailable": "Retains scientific FAO-56 water balance since ML t+3d was rejected against persistence",
        "data_freshness_and_confidence": "REJECTED_BASELINE_NOT_BEATEN for ML; deterministic FAO-56 serves MODERATE/LOW estimate",
        "prediction_prevention_conditions": ["ML t+3d output suppressed from production; FAO-56 + rain deferral active"],
    },
    {
        "engine_id": "weather_heat_stress",
        "engine_name": "48h Extreme Heat Stress Risk Engine",
        "primary_ml_model": "weather_heat_stress_48h_classifier",
        "primary_real_world_source": "Open-Meteo Live NWP Temperature/Max Forecast + ERA5 Heat Stress ML (Tmax >= 37.5 C)",
        "alternative_real_world_sources": ["NASA POWER Agroclimatology", "Farmer Local Weather Observation (<=48h)"],
        "historical_regional_fallback": "ERA5-Land Nearest Indian Hub Historical Daily Record (era5_daily_all_hubs.csv)",
        "scientific_calculation_fallback": "Month-of-year South India / Regional Climatology thermal threshold check (>= 37.5 C flag)",
        "safe_farmer_output_when_unavailable": "Early-morning cooling irrigation advisory & heat screening from regional seasonal norm",
        "data_freshness_and_confidence": "APPROVED_PRODUCTION ML calibrated on 2020-2026 ERA5 chronological holdout",
        "prediction_prevention_conditions": ["Does not override live heatwave warnings from IMD / Open-Meteo"],
    },
    {
        "engine_id": "weather_dry_spell",
        "engine_name": "7-Day Dry Spell & Moisture Stress Risk",
        "primary_ml_model": "weather_dry_spell_7d_classifier",
        "primary_real_world_source": "Open-Meteo 7-day Rainfall & ET0 NWP + ERA5 7-day Dry Spell Classifier",
        "alternative_real_world_sources": ["NASA POWER Solar/ET0 Context", "FAO-56 Accumulated Deficit Calculation"],
        "historical_regional_fallback": "ERA5-Land Nearest Hub 7-Day Net Water Balance Archive",
        "scientific_calculation_fallback": "7-day Effective Rainfall minus Crop ETc deficit computation",
        "safe_farmer_output_when_unavailable": "Surface mulch & split irrigation planning advice anchored to soil texture AWC",
        "data_freshness_and_confidence": "APPROVED_PRODUCTION synoptic dry-spell probability",
        "prediction_prevention_conditions": ["Deferred whenever >=10mm effective rainfall is logged or forecast"],
    },
    {
        "engine_id": "weather_heavy_rain",
        "engine_name": "48h Heavy Rainfall Hazard Engine",
        "primary_ml_model": "weather_heavy_rain_48h_classifier",
        "primary_real_world_source": "Open-Meteo Hourly Precipitation & Rain Probability NWP Forecast",
        "alternative_real_world_sources": ["NASA POWER Precipitation Archive", "Farmer Rain/Storm Log"],
        "historical_regional_fallback": "ERA5-Land 12-Hub Daily Precipitation Archive + Seasonal Monsoon Climatology",
        "scientific_calculation_fallback": "Deterministic rain-gate rule (>= 10 mm / PoP >= 40% holds spray & defers irrigation/urea)",
        "safe_farmer_output_when_unavailable": "Clear disclosure that synoptic ML is research-only (low PR-AUC); check local clouds & IMD warnings",
        "data_freshness_and_confidence": "RESEARCH_PROTOTYPE_LOW_PRECISION — deterministic NWP + Stull rules govern action",
        "prediction_prevention_conditions": ["ML classifier never suppresses live heavy-rain safety holds"],
    },
    {
        "engine_id": "spray_safety",
        "engine_name": "Foliar & Pesticide Spray Safety Gate",
        "primary_ml_model": "spray_morning_window_classifier",
        "primary_real_world_source": "Open-Meteo Wind Speed, Gusts, Temp, RH%, Rain Prob NWP",
        "alternative_real_world_sources": ["Farmer Field Wind Observation (< 48h)"],
        "historical_regional_fallback": "ERA5-Land Nearest Hub Archive (historical context ONLY — spray gate locks safely offline)",
        "scientific_calculation_fallback": "Stull (2011) Wet-Bulb / Delta T (2-8 C window), Wind (< 15 km/h), Gust (< 22 km/h), Rain Prob (< 25%)",
        "safe_farmer_output_when_unavailable": "SPRAY GATE LOCKED (is_safe_now=False) whenever live wind/rain telemetry is offline (Tier >= 4)",
        "data_freshness_and_confidence": "RESEARCH_PROTOTYPE_LOW_PRECISION ML stays gated; deterministic physics Delta-T is authoritative",
        "prediction_prevention_conditions": ["Never approves spraying if fallback_level >= 4 or any Stull/wind/rain threshold fails"],
    },
    {
        "engine_id": "sowing_suitability",
        "engine_name": "14-Day Sowing Establishment & Seed Rate Engine",
        "primary_ml_model": "sowing_establishment_classifier",
        "primary_real_world_source": "Open-Meteo 14d Forecast Moisture/Rain + ERA5 Sowing Classifier + SeedSowingEngine (ICAR/TNAU)",
        "alternative_real_world_sources": ["Nearest ERA5-Land Hub Moisture History", "Crop Seasonal Window Catalog"],
        "historical_regional_fallback": "Regional Kharif/Rabi/Zaid crop-variety sowing window & seed rate tables",
        "scientific_calculation_fallback": "Total Seed (kg) = ICAR Seed Rate (kg/ha) * Geodesic Parcel Area (ha)",
        "safe_farmer_output_when_unavailable": "Provides variety selection & per-hectare rate; restricts total bag quantity when area <= 0",
        "data_freshness_and_confidence": "APPROVED_PRODUCTION establishment model + deterministic ICAR seed rate table",
        "prediction_prevention_conditions": ["Non-agricultural parcels restricted by LandValidationService"],
    },
    {
        "engine_id": "irrigation_scheduling",
        "engine_name": "FAO-56 Field Irrigation Engine (Non-ML Scientific)",
        "primary_ml_model": None,
        "primary_real_world_source": "FAO-56 Crop Water Balance (Kc * ET0) + Soil Moisture Tier Resolution",
        "alternative_real_world_sources": ["Open-Meteo ET0 & Effective Rain", "GDD Crop Stage since sowing_date"],
        "historical_regional_fallback": "ERA5-Land Historical ET0 + Seasonal Climatology + USDA Soil AWC Defaults",
        "scientific_calculation_fallback": "AWC * Rooting Depth (TAW), Depletion Factor p (RAW), Hydraulic Max Depth Split, System Efficiency (Drip/Flood)",
        "safe_farmer_output_when_unavailable": "Hand soil-feel test 10cm deep + Paddy Late-Maturity pre-harvest drain guidance (0 L recommended)",
        "data_freshness_and_confidence": "SCIENTIFICALLY_CALCULATED (HIGH/MODERATE when live weather + field size; LOW without area/sowing date)",
        "prediction_prevention_conditions": ["Paddy late_maturity forces 0 L drain advice; parcel area <= 0 withholds litres/m3; rain deferral active"],
    },
    {
        "engine_id": "fertilizer_nutrient",
        "engine_name": "ICAR / TNAU STCR Nutrient & Fertilizer Engine",
        "primary_ml_model": "fertilizer_response_model",
        "primary_real_world_source": "Farmer Soil Health Card NPK + ICAR/TNAU STCR Crop Nutrient Formulas + Parcel NDVI Vigor",
        "alternative_real_world_sources": ["Zenodo 5026751 Trial Calibration Pipeline (research ref only)", "ISRIC SoilGrids regional context"],
        "historical_regional_fallback": "TNAU / ICAR Crop-Specific Blanket NPK Schedule adapted by soil texture leaching tier",
        "scientific_calculation_fallback": "Split Basal / Tillering / Panicle Urea-DAP-MOP chemistry with strict per-pass maximum dosage caps",
        "safe_farmer_output_when_unavailable": "Per-acre ICAR NPK rate guidance with explicit neutral pH (6.5-7.5) & medium SOC assumptions",
        "data_freshness_and_confidence": "SCIENTIFIC_ENGINE_PRESERVED; Soil Health Card -> MEASURED, no NPK lab test -> SCIENTIFICALLY_CALCULATED",
        "prediction_prevention_conditions": ["area_acres <= 0 strictly outputs 0.0 kg total fertilizer (unsafe broadcast prevented); >=10mm rain holds top-dressing"],
    },
    {
        "engine_id": "disease_pest_risk",
        "engine_name": "Crop Pest & Disease Weather-Stage Risk Screening",
        "primary_ml_model": "disease_pest_intelligence",
        "primary_real_world_source": "Weather (Tavg, RH%, Rain, Magnus Dewpoint Leaf-Wetness Proxy) + GDD Growth Stage + Farmer Notes",
        "alternative_real_world_sources": ["Satellite Canopy Stress Flag", "ERA5 Seasonal Climatology & Zone Calendar"],
        "historical_regional_fallback": "ICAR / TNAU Non-Chemical IPM & Regional Pest-Season Matrix (Kharif/NE Monsoon/SW Monsoon/Winter)",
        "scientific_calculation_fallback": "Pathogen-specific hygrothermal risk bounds + Leaf-Wetness proxy + Spray Safety Coupling",
        "safe_farmer_output_when_unavailable": "Provides crop-specific preventive W-pattern scouting & trap guidance explicitly marked UNCONFIRMED_RISK_SCREENING",
        "data_freshness_and_confidence": "RULE_BASED / DATA_PIPELINE_VALIDATED_DIAGNOSIS_DISABLED (PlantVillage studio ML stays disabled)",
        "prediction_prevention_conditions": ["Never outputs confirmed pathology diagnosis or chemical sprays when Spray Gate is locked"],
    },
    {
        "engine_id": "market_agmarknet_price",
        "engine_name": "AGMARKNET Wholesale Mandi Price Forecast (2017 Panel)",
        "primary_ml_model": "mandi_price_7d_regressor",
        "primary_real_world_source": "Live AGMARKNET / data.gov.in Wholesale Arrivals Feed",
        "alternative_real_world_sources": ["Farmer Local Buyer Quote Observation (USER_REPORTED)", "Persisted MandiPriceModel DB Rows"],
        "historical_regional_fallback": "AGMARKNET Verified Historical Panel (2012-2017) + TN Cotton 2025 + Comparable MSP Band",
        "scientific_calculation_fallback": "Price persistence baseline & MSP benchmark range",
        "safe_farmer_output_when_unavailable": "Regional MSP / APMC benchmark band clearly flagged historical/estimate + moisture deduction reminder",
        "data_freshness_and_confidence": "HISTORICAL_BASELINE_2017_ONLY — old observations explicitly stamped stale",
        "prediction_prevention_conditions": ["Never labels benchmark/2017 panels as live mandi quotes"],
    },
    {
        "engine_id": "market_agmarknet_direction",
        "engine_name": "AGMARKNET 7-Day Directional Price Signal",
        "primary_ml_model": "mandi_direction_7d_classifier",
        "primary_real_world_source": "Live AGMARKNET Daily Price & Arrival Momentum",
        "alternative_real_world_sources": ["Recent MandiPriceModel DB Trend", "TN Cotton Weekly Trend"],
        "historical_regional_fallback": "Historical trend sign across verified DB / archive rows",
        "scientific_calculation_fallback": "Neutral persistence expectation (`STABLE`) when momentum series is unavailable",
        "safe_farmer_output_when_unavailable": "Advises checking local APMC moisture & grading deductions rather than speculative hold bets",
        "data_freshness_and_confidence": "HISTORICAL_BASELINE_2017_ONLY; withheld when recent series is absent",
        "prediction_prevention_conditions": ["Withheld whenever fresh >=7-day market quotes do not exist"],
    },
    {
        "engine_id": "market_wfp_retail",
        "engine_name": "WFP / Consumer Affairs Monthly Retail Benchmark",
        "primary_ml_model": "wfp_india_monthly_price_regressor",
        "primary_real_world_source": "WFP HDX India Consumer Food Price Bulletin (through 2026-10-15, INR/kg)",
        "alternative_real_world_sources": ["Live AGMARKNET Feed (when configured)"],
        "historical_regional_fallback": "Latest dated WFP Retail median by state & commodity paired with MSP farm-gate wholesale band",
        "scientific_calculation_fallback": "Persistence random-walk baseline + empirical 90% conformal spread (+/-13.8% rel)",
        "safe_farmer_output_when_unavailable": "Reports WFP consumer retail INR/kg distinctly from wholesale farm-gate INR/quintal",
        "data_freshness_and_confidence": "RESEARCH_PROTOTYPE_PERSISTENCE_COMPETITIVE (keeps weak monthly ML gated unless persistence beaten)",
        "prediction_prevention_conditions": ["Never converts consumer retail milled Rice INR/kg into fake raw Paddy quintal offers"],
    },
    {
        "engine_id": "market_tn_cotton_weekly",
        "engine_name": "Tamil Nadu District Cotton Weekly APMC Engine",
        "primary_ml_model": "tn_cotton_weekly_price_regressor",
        "primary_real_world_source": "Zenodo 20152373 Salem & Perambalur Weekly APMC Price & Weather (2010-2025)",
        "alternative_real_world_sources": ["Farmer Local Cotton Quote Observation", "Live AGMARKNET Feed"],
        "historical_regional_fallback": "Latest 2025 district APMC wholesale record (Salem / Perambalur) + MSP Cotton Reference",
        "scientific_calculation_fallback": "Persistence random-walk baseline when 4-week volatility widens",
        "safe_farmer_output_when_unavailable": "Displays dated district APMC wholesale band + staple length/moisture verification reminder",
        "data_freshness_and_confidence": "RESEARCH_PROTOTYPE_PERSISTENCE_COMPETITIVE (strictly scoped to Salem & Perambalur through 2025)",
        "prediction_prevention_conditions": ["Explicitly stamps archive date (`2025-Wxx`) so old quotes are never mistaken for today's clearing price"],
    },
    {
        "engine_id": "satellite_next_ndvi",
        "engine_name": "Sentinel-2 Optical Canopy Trajectory & Gap-Fill",
        "primary_ml_model": "sentinel2_next_ndvi_regressor",
        "primary_real_world_source": "Copernicus Sentinel-2 L2A Cloud-Masked COG (B04, B08, B11, SCL 10m) / ISRO Bhoonidhi STAC",
        "alternative_real_world_sources": ["Latest Persisted Clear SatelliteRecordModel (`is_sample=False`, Exact `recorded_date`)"],
        "historical_regional_fallback": "Carried-forward historical optical observation with exact acquisition date disclosure",
        "scientific_calculation_fallback": "GDD Growth Stage + Temperature + Root-Zone Moisture Canopy Stress Screening (`ndvi_value=None`)",
        "safe_farmer_output_when_unavailable": "Canopy stress screening guidance + Field Leaf Color Chart inspection without fabricating NDVI decimals",
        "data_freshness_and_confidence": "RESEARCH_PROTOTYPE (kept gated; persistence & deterministic slope preserved)",
        "prediction_prevention_conditions": ["Never fabricates synthetic NDVI values; blocks analysis on non-agricultural boundaries"],
    },
    {
        "engine_id": "satellite_anomaly",
        "engine_name": "Satellite Multi-Band Canopy Anomaly Detector",
        "primary_ml_model": "sentinel2_vegetation_anomaly_detector",
        "primary_real_world_source": "Copernicus Sentinel-2 L2A Cloud-Masked NDVI & NDMI + Weather Context",
        "alternative_real_world_sources": ["Recent Historical Satellite Scene", "Agro-Climatic Hydrology Water-Stress Index"],
        "historical_regional_fallback": "Parcel multi-temporal NDVI change vs baseline persistence",
        "scientific_calculation_fallback": "Threshold screening (`NDVI < 0.38` stress alert vs expected growth-stage canopy curve)",
        "safe_farmer_output_when_unavailable": "Flags visual spot-checking for pests/moisture stress whenever clouds block optical scenes",
        "data_freshness_and_confidence": "RESEARCH_PROTOTYPE_UNSUPERVISED (informational research anomaly check only)",
        "prediction_prevention_conditions": ["Withheld when cloud cover >= 30% or valid parcel pixel count < 10"],
    },
]


class FallbackMatrixService:
    """Authoritative runtime & inspection catalog of all 18 GeoPulse engine fallback hierarchies."""

    @classmethod
    def get_full_matrix(cls) -> Dict[str, Any]:
        entries: List[Dict[str, Any]] = []
        status_counts: Dict[str, int] = {}
        ml_entries_covered = 0

        for spec in _FALLBACK_MATRIX_SPECS:
            m_name = spec["primary_ml_model"]
            card = _load_card(m_name) if m_name else {}
            readiness = (
                card.get("promotion_status")
                if m_name
                else "NON_ML_SCIENTIFIC_AUTHORITATIVE"
            ) or "NOT_FOUND_IN_REGISTRY"
            version = card.get("version") if m_name else "FAO-56 / STCR Scientific"
            if m_name:
                ml_entries_covered += 1

            status_counts[readiness] = status_counts.get(readiness, 0) + 1
            entries.append({
                **spec,
                "readiness_status": readiness,
                "model_version": version,
            })

        return {
            "matrix_version": "2.0.0",
            "total_engines": len(entries),
            "ml_registry_entries_covered": ml_entries_covered,
            "readiness_breakdown": status_counts,
            "engines": entries,
        }

    @classmethod
    def get_engine_spec(cls, engine_id: str) -> Dict[str, Any]:
        for item in cls.get_full_matrix()["engines"]:
            if item["engine_id"] == engine_id:
                return item
        return {}
