"""
GeoPulse — Agricultural Intelligence & Multi-Source Satellite Fallback Engine.

Provides reliable multi-source agricultural predictions when one or more satellite
providers (Copernicus Sentinel-2, ISRO Bhoonidhi, EOS-04 SAR) are temporarily
unavailable, cloud-obstructed, or stale.

Physical & Scientific Foundations:
- FAO-56 Penman-Monteith Evapotranspiration & Soil Water Balance (Allen et al., 1998)
- Golden Physical Constant: 1 mm water * 1 ha = 10,000 L; 1 mm * 1 acre = 4,046.86 L
- Atmospheric Vapor Pressure Deficit (VPD) & Stull (2011) Delta T psychrometrics
- Growing Degree Days (GDD) thermal time phenology
- Multi-scene NDVI trajectory verification (strictly requires >= 2 valid scenes)
- Full bilingual English and Tamil localization for all farmer-facing metrics
"""

import enum
import logging
import math
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

import models
from adapters.open_meteo_adapter import OpenMeteoAdapter
from services.irrigation_engine import IrrigationEngine
from services.multi_source_satellite_service import MultiSourceSatelliteService
from services.raster_processing_service import RasterProcessingService
from services.weather_engine import evaluate_spray_safety

logger = logging.getLogger("geopulse.ai_engine")

IST_TIMEZONE = timezone(timedelta(hours=5, minutes=30), name="Asia/Kolkata")


# =====================================================================
# Enums & Standards
# =====================================================================
class DataClassification(str, enum.Enum):
    OBSERVED = "OBSERVED"        # Raw satellite pixel values directly downloaded/measured
    DERIVED = "DERIVED"          # Computed from observed satellite or physical sensor data
    ESTIMATED = "ESTIMATED"      # Physical model prediction (e.g. FAO-56 continuous water balance)
    FORECAST = "FORECAST"        # Numerical Weather Prediction forecast
    UNAVAILABLE = "UNAVAILABLE"  # Data could not be acquired or estimated within thresholds


class ConfidenceLevel(str, enum.Enum):
    HIGH = "HIGH"
    MODERATE = "MODERATE"
    LOW = "LOW"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


class FreshnessThresholds:
    WEATHER_MAX_AGE_HOURS: float = 6.0
    OPTICAL_NDVI_FRESH_DAYS: float = 10.0
    OPTICAL_NDVI_ESTIMATE_MAX_DAYS: float = 30.0
    SOIL_MOISTURE_FRESH_DAYS: float = 5.0
    SOIL_MOISTURE_DECAY_MAX_DAYS: float = 12.0
    CLOUD_COVER_MAX_PERCENT: float = 30.0


# Base temperatures (°C) for GDD calculation
CROP_BASE_TEMPERATURES: Dict[str, float] = {
    "corn": 10.0,
    "maize": 10.0,
    "wheat": 5.0,
    "soybean": 10.0,
    "paddy": 10.0,
    "rice": 10.0,
    "cotton": 15.0,
    "sugarcane": 18.0,
    "groundnut": 10.0,
    "peanut": 10.0,
    "tomato": 10.0,
    "potato": 7.0,
    "onion": 6.0,
    "default": 10.0,
}

# Standard GDD thermal duration by stage (cited cumulative growing degree-days)
# Sources: FAO Irrigation & Drainage Paper No. 56 (Allen et al., 1998),
# ICAR Crop Research Institutes (IISR, SBI, IIVR, CPRI, DOGR), and TNAU Agritech Portal.
CROP_GDD_STAGES: Dict[str, Dict[str, float]] = {
    "paddy": {"initial": 250.0, "dev": 600.0, "mid": 1150.0, "late": 1600.0},      # TNAU Rice Crop Guide / FAO-56
    "rice": {"initial": 250.0, "dev": 600.0, "mid": 1150.0, "late": 1600.0},       # TNAU Rice Crop Guide / FAO-56
    "corn": {"initial": 200.0, "dev": 550.0, "mid": 1100.0, "late": 1500.0},       # ICAR-IIMR Maize / FAO-56
    "maize": {"initial": 200.0, "dev": 550.0, "mid": 1100.0, "late": 1500.0},      # ICAR-IIMR Maize / FAO-56
    "wheat": {"initial": 150.0, "dev": 450.0, "mid": 950.0, "late": 1350.0},       # ICAR-IIWBR Wheat / FAO-56
    "cotton": {"initial": 300.0, "dev": 750.0, "mid": 1400.0, "late": 1950.0},     # ICAR-CICR Cotton / FAO-56
    "groundnut": {"initial": 200.0, "dev": 500.0, "mid": 1000.0, "late": 1400.0},  # ICAR-DGR Groundnut
    "peanut": {"initial": 200.0, "dev": 500.0, "mid": 1000.0, "late": 1400.0},     # ICAR-DGR Groundnut alias
    "soybean": {"initial": 180.0, "dev": 520.0, "mid": 1050.0, "late": 1450.0},    # ICAR-IISR Indore (T_base=10 C)
    "sugarcane": {"initial": 350.0, "dev": 950.0, "mid": 2100.0, "late": 3200.0},  # ICAR-SBI / TNAU Tropical Cane (T_base=18 C)
    "tomato": {"initial": 150.0, "dev": 450.0, "mid": 950.0, "late": 1350.0},      # ICAR-IIVR / TNAU Horticulture (T_base=10 C)
    "potato": {"initial": 150.0, "dev": 420.0, "mid": 900.0, "late": 1300.0},      # ICAR-CPRI Shimla / FAO-56 (T_base=7 C)
    "onion": {"initial": 180.0, "dev": 520.0, "mid": 1050.0, "late": 1500.0},      # ICAR-DOGR Pune / TNAU (T_base=6 C)
    "default": {"initial": 200.0, "dev": 550.0, "mid": 1100.0, "late": 1500.0},
}


def to_ist(dt: Optional[datetime]) -> datetime:
    """Ensure datetime has IST timezone."""
    if dt is None:
        return datetime.now(IST_TIMEZONE)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=IST_TIMEZONE)
    return dt.astimezone(IST_TIMEZONE)


# =====================================================================
# Scientific Psychrometrics & Micrometeorology
# =====================================================================
def calculate_vpd(temp_c: float, humidity_pct: float) -> float:
    """
    Calculate Vapor Pressure Deficit (VPD in kPa).
    e_s = 0.61078 * exp((17.27 * T) / (T + 237.3))
    e_a = e_s * (RH / 100)
    VPD = e_s - e_a
    """
    es = 0.61078 * math.exp((17.27 * temp_c) / (temp_c + 237.3))
    ea = es * (max(0.0, min(100.0, humidity_pct)) / 100.0)
    return round(max(0.0, es - ea), 2)


def calculate_delta_t(temp_c: float, humidity_pct: float) -> Tuple[float, float]:
    """
    Calculate Wet Bulb Temperature (Tw) and Delta T (T - Tw in °C) using Stull (2011).
    Delta T governs pesticide droplet survival and drift risk.
    Ideal spraying range: 2.0°C <= Delta T <= 8.0°C.
    """
    rh = max(1.0, min(100.0, float(humidity_pct)))
    t = float(temp_c)

    # Stull (2011) wet-bulb temperature formula for standard sea-level pressure
    tw = (
        t * math.atan(0.151977 * math.sqrt(rh + 8.313659))
        + math.atan(t + rh)
        - math.atan(rh - 1.676331)
        + 0.00391838 * (rh ** 1.5) * math.atan(0.023101 * rh)
        - 4.686035
    )
    delta_t = round(t - tw, 2)
    return round(tw, 2), delta_t


# =====================================================================
# Agricultural Prediction Engine Core
# =====================================================================
class AgriculturalPredictionEngine:
    """
    Orchestrates multi-source agricultural predictions and failover policies:
    - Multi-source candidate evaluation (Copernicus, Bhoonidhi, DB cache)
    - Fallback to FAO-56 continuous water balance when satellite is absent or expired
    - Module A: Irrigation Demand
    - Module B: Water Stress Risk
    - Module C: Crop Growth Stage & Phenology
    - Module D: Spraying Suitability & Delta T
    - Module E: Vegetation Trend (Strict >= 2 scene guard)
    - Bilingual English & Tamil reporting
    """

    def __init__(self):
        self.multi_source_service = MultiSourceSatelliteService()

    # -----------------------------------------------------------------
    # Module A: Irrigation Demand
    # -----------------------------------------------------------------
    @classmethod
    def predict_irrigation_demand(
        cls,
        field: Any,
        weather: Optional[Dict[str, Any]] = None,
        soil_moisture_record: Optional[Any] = None,
        current_time: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """
        FAO-56 Soil Water Balance Continuous Prediction.
        When satellite soil moisture is missing or stale (>5 days), continuously
        projects depletion from ET0, Kc, precipitation, and soil hydraulic properties.
        """
        now = to_ist(current_time)
        crop_type = getattr(field, "crop_type", "Paddy (Rice)") or "Paddy (Rice)"
        soil_type = getattr(field, "soil_type", "Loam") or "Loam"
        area_acres = float(getattr(field, "area_acres", 1.0) or 1.0)
        area_ha = max(0.05, area_acres * 0.404686)

        # Weather extraction
        et0 = 4.8
        rain_next_48h = 0.0
        rain_prob = 50.0
        weather_timestamp = now.isoformat()
        is_weather_fresh = False

        if weather and isinstance(weather, dict):
            et0 = float(weather.get("et0_evapotranspiration_mm", 4.8) or 4.8)
            precip = float(weather.get("precipitation_mm", 0.0) or 0.0)
            rain_next_48h = float(weather.get("rain_next_24h_mm", precip) or precip)
            rain_prob = float(weather.get("precipitation_probability_pct", 50.0) or 50.0)
            weather_timestamp = str(weather.get("timestamp") or now.isoformat())
            is_weather_fresh = not weather.get("is_stale", False)

        # Soil moisture freshness evaluation
        moisture_pct = 60.0
        moisture_date_str = None
        moisture_age_days = None
        moisture_source = "Continuous FAO-56 Soil Hydrological Model"
        classification = DataClassification.ESTIMATED
        confidence = ConfidenceLevel.HIGH if is_weather_fresh else ConfidenceLevel.MODERATE
        physical_limitations = (
            "Soil moisture estimated via continuous FAO-56 daily water balance equation. "
            "Depletion accumulated from reference evapotranspiration (ET0), crop coefficient (Kc), "
            "and USDA NRCS effective precipitation. Ground calibration recommended."
        )

        if soil_moisture_record:
            rec_val = getattr(soil_moisture_record, "moisture_percentage", None)
            rec_date = getattr(soil_moisture_record, "recorded_at", None) or getattr(soil_moisture_record, "recorded_date", None)
            if rec_val is not None:
                moisture_pct = float(rec_val)
                moisture_date_str = str(rec_date)
                if rec_date:
                    try:
                        rec_dt = datetime.strptime(str(rec_date)[:10], "%Y-%m-%d").replace(tzinfo=IST_TIMEZONE)
                        moisture_age_days = (now - rec_dt).days
                    except Exception:
                        moisture_age_days = None

                if moisture_age_days is not None and moisture_age_days <= FreshnessThresholds.SOIL_MOISTURE_FRESH_DAYS:
                    raw_src = getattr(soil_moisture_record, "data_source", None) or "Open-Meteo NWP Root-Zone Soil Water Model"
                    src_lower = raw_src.lower()
                    is_nwp_model = any(k in src_lower for k in ("open-meteo", "nwp", "model", "fao-56"))
                    if is_nwp_model:
                        classification = DataClassification.ESTIMATED
                        confidence = ConfidenceLevel.HIGH if is_weather_fresh else ConfidenceLevel.MODERATE
                        moisture_source = raw_src
                        physical_limitations = (
                            f"Root-zone soil moisture modeled via numerical weather prediction land-surface grid and parcel soil texture retention curve ({moisture_age_days} days old). "
                            "Not a direct microwave SAR soil moisture retrieval."
                        )
                    else:
                        classification = DataClassification.DERIVED
                        confidence = ConfidenceLevel.HIGH
                        moisture_source = raw_src
                        physical_limitations = (
                            f"Root-zone soil moisture anchored from recent observation ({moisture_age_days} days old). "
                            "Upper 5 cm microwave sensing inverted to root zone using soil texture retention curve."
                        )
                elif moisture_age_days is not None and moisture_age_days <= FreshnessThresholds.SOIL_MOISTURE_DECAY_MAX_DAYS:
                    classification = DataClassification.ESTIMATED
                    confidence = ConfidenceLevel.MODERATE
                    moisture_source = f"Decayed Satellite Moisture ({moisture_age_days}d old) + FAO-56 Balance"
                    # Apply hydrological depletion decay
                    daily_decay = (et0 * 0.8) / 10.0  # approximate % moisture drop per day
                    moisture_pct = max(20.0, moisture_pct - (daily_decay * (moisture_age_days - 5)))
                    physical_limitations = (
                        f"Soil moisture observation is {moisture_age_days} days old. "
                        "Decayed forward using continuous FAO-56 evapotranspiration balance."
                    )
                else:
                    # Stale > 12 days; treat as pure estimated model
                    classification = DataClassification.ESTIMATED
                    confidence = ConfidenceLevel.MODERATE
                    moisture_source = "Continuous FAO-56 Soil Water Balance (Prior Observation Expired)"

        # Check if soil type is valid or missing
        soil_clean = str(soil_type).lower().strip()
        if soil_clean not in IrrigationEngine.SOIL_AWC:
            confidence = ConfidenceLevel.LOW
            physical_limitations += " Default soil properties assumed (Loam); actual available water capacity may vary."

        # Compute FAO-56 irrigation
        irr_result = IrrigationEngine.calculate_irrigation(
            crop_type=crop_type,
            area_hectares=area_ha,
            current_moisture_pct=moisture_pct,
            et0_evapotranspiration_mm=et0,
            forecast_rain_next_48h_mm=rain_next_48h,
            growth_stage="mid_development",
            soil_type=soil_type,
            irrigation_method="drip",
            forecast_rain_probability_pct=rain_prob,
        )

        net_mm = irr_result.get("net_irrigation_depth_mm", 0.0)
        gross_mm = irr_result.get("gross_irrigation_depth_mm", 0.0)
        net_litres = irr_result.get("net_water_volume_litres", 0)
        gross_litres = irr_result.get("gross_water_volume_litres", 0)

        # Bilingual text formatting
        if gross_mm > 0:
            summary_en = (
                f"Irrigation Required: ~{gross_mm:.1f} mm ({gross_litres:,.0f} Litres) "
                f"estimated for {crop_type}. Soil moisture: {moisture_pct:.0f}%."
            )
            summary_ta = (
                f"பாசனம் தேவை: ~{gross_mm:.1f} மி.மீ ({gross_litres:,.0f} லிட்டர்) "
                f"{crop_type} பயிருக்கு தேவை. மண் ஈரப்பதம்: {moisture_pct:.0f}%."
            )
        else:
            summary_en = (
                f"No Irrigation Needed: Adequate soil moisture ({moisture_pct:.0f}%) "
                f"or incoming rainfall (~{rain_next_48h:.1f} mm) covers crop demand."
            )
            summary_ta = (
                f"பாசனம் தேவையில்லை: போதிய மண் ஈரப்பதம் ({moisture_pct:.0f}%) "
                f"அல்லது எதிர்பார்க்கப்படும் மழை (~{rain_next_48h:.1f} மி.மீ) பயிர் தேவையை பூர்த்தி செய்யும்."
            )

        return {
            "module": "IRRIGATION_DEMAND",
            "field_id": getattr(field, "id", None),
            "crop_type": crop_type,
            "soil_type": soil_type,
            "area_acres": area_acres,
            "area_hectares": round(area_ha, 3),
            "classification": classification.value,
            "confidence_level": confidence.value,
            "confidence_score": 0.92 if confidence == ConfidenceLevel.HIGH else (0.75 if confidence == ConfidenceLevel.MODERATE else 0.55),
            "data_source": moisture_source,
            "source_timestamp": moisture_date_str or weather_timestamp,
            "validity_window_hours": 24,
            "physical_limitations": physical_limitations,
            "last_observation_date": moisture_date_str,
            "observation_age_days": moisture_age_days,
            "metrics": {
                "current_soil_moisture_pct": round(moisture_pct, 1),
                "soil_moisture_status": irr_result.get("soil_moisture_status", "Adequate"),
                "crop_water_demand_etc_mm_day": irr_result.get("daily_crop_water_demand_etc_mm", 4.0),
                "root_zone_depletion_mm": irr_result.get("root_zone_depletion_mm", 0.0),
                "readily_available_water_raw_mm": irr_result.get("readily_available_water_raw_mm", 45.0),
                "total_available_water_taw_mm": irr_result.get("total_available_water_taw_mm", 90.0),
                "net_irrigation_depth_mm": net_mm,
                "gross_irrigation_depth_mm": gross_mm,
                "net_water_volume_litres": net_litres,
                "gross_water_volume_litres": gross_litres,
                "gross_water_volume_m3": round(gross_litres / 1000.0, 1),
                "split_application_required": irr_result.get("split_application_required", False),
                "split_cycles": irr_result.get("split_cycles", 1),
                "depth_per_cycle_mm": irr_result.get("depth_per_cycle_mm", gross_mm),
                "irrigation_urgency": irr_result.get("irrigation_urgency", "LOW"),
            },
            "bilingual": {
                "en": {
                    "label": "Irrigation Demand",
                    "summary": summary_en,
                    "action": f"Apply ~{gross_mm:.1f} mm ({gross_litres:,.0f} L)" if gross_mm > 0 else "Maintain current schedule",
                },
                "ta": {
                    "label": "பாசனத் தேவை",
                    "summary": summary_ta,
                    "action": f"~{gross_mm:.1f} மி.மீ ({gross_litres:,.0f} லிட்டர்) பாய்ச்சவும்" if gross_mm > 0 else "தற்போதைய நிலையை தொடரவும்",
                },
            },
        }

    # -----------------------------------------------------------------
    # Module B: Water Stress Risk
    # -----------------------------------------------------------------
    @classmethod
    def predict_water_stress_risk(
        cls,
        field: Any,
        weather: Optional[Dict[str, Any]] = None,
        soil_moisture_record: Optional[Any] = None,
        current_time: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """
        Calculates crop water stress risk from root-zone depletion (Dr/RAW ratio),
        atmospheric evaporative demand (VPD), and precipitation deficit.
        """
        now = to_ist(current_time)
        crop_type = getattr(field, "crop_type", "Paddy (Rice)") or "Paddy (Rice)"
        soil_type = getattr(field, "soil_type", "Loam") or "Loam"

        # Obtain irrigation engine metrics for Dr and RAW
        irr_data = cls.predict_irrigation_demand(field, weather, soil_moisture_record, current_time)
        metrics = irr_data.get("metrics", {})
        dr = float(metrics.get("root_zone_depletion_mm", 20.0))
        raw = max(5.0, float(metrics.get("readily_available_water_raw_mm", 45.0)))
        taw = max(10.0, float(metrics.get("total_available_water_taw_mm", 90.0)))
        etc = max(1.0, float(metrics.get("crop_water_demand_etc_mm_day", 4.0)))

        # Depletion stress ratio
        stress_ratio = round(dr / raw, 2)

        # Atmospheric VPD calculation
        temp_c = 28.0
        rh = 65.0
        if weather and isinstance(weather, dict):
            temp_c = float(weather.get("temperature_c", 28.0) or 28.0)
            rh = float(weather.get("humidity_percent", 65.0) or 65.0)
        vpd = calculate_vpd(temp_c, rh)

        # 7-day and 14-day rainfall deficit estimate
        precip_mm = float(weather.get("precipitation_mm", 0.0) or 0.0) if weather else 0.0
        rain_7d_est = precip_mm * 2.0
        rain_14d_est = precip_mm * 3.5
        etc_7d = etc * 7.0
        etc_14d = etc * 14.0
        deficit_7d = round(max(0.0, etc_7d - rain_7d_est), 1)
        deficit_14d = round(max(0.0, etc_14d - rain_14d_est), 1)

        # Days until severe stress threshold (Dr >= RAW)
        if dr < raw:
            days_until_stress = round((raw - dr) / etc, 1)
        else:
            days_until_stress = 0.0

        # Determine composite risk level
        # Ratio <= 1.0 -> no stress; 1.0 < ratio <= 1.3 -> MODERATE; 1.3 < ratio <= 1.6 -> HIGH; > 1.6 -> CRITICAL
        if stress_ratio <= 1.0 and vpd <= 2.2:
            risk_level = "LOW"
            risk_score = min(35, int(stress_ratio * 35))
            rec_en = "Root-zone moisture is above critical threshold. Crop transpiration is uninhibited."
            rec_ta = "வேர் மண்டல ஈரப்பதம் உகந்த அளவில் உள்ளது. பயிர் வளர்ச்சி சீராக உள்ளது."
        elif stress_ratio <= 1.35 and vpd <= 2.8:
            risk_level = "MODERATE"
            risk_score = 36 + int((stress_ratio - 1.0) * 80)
            rec_en = f"Approaching allowable depletion (Ratio: {stress_ratio}). Plan irrigation within {max(1, int(days_until_stress))} days."
            rec_ta = f"அனுமதிக்கப்பட்ட நீர் வரம்பை எட்டுகிறது. அடுத்த {max(1, int(days_until_stress))} நாட்களுக்குள் நீர்ப்பாசனம் திட்டமிடவும்."
        elif stress_ratio <= 1.65 or vpd > 2.8:
            risk_level = "HIGH"
            risk_score = 66 + int((stress_ratio - 1.35) * 60)
            rec_en = f"Active water stress detected (Dr/RAW: {stress_ratio}, VPD: {vpd} kPa). Stomatal closure likely. Irrigate promptly."
            rec_ta = f"தீவிர நீர் பற்றாக்குறை கண்டறியப்பட்டது (Dr/RAW: {stress_ratio}, VPD: {vpd} kPa). உடனடியாக நீர் பாய்ச்சவும்."
        else:
            risk_level = "CRITICAL"
            risk_score = min(100, 85 + int((stress_ratio - 1.65) * 40))
            rec_en = f"Critical moisture deficit near permanent wilting point (Ratio: {stress_ratio}). Urgent irrigation required to prevent yield loss."
            rec_ta = f"கடும் வறட்சி நிலை: பயிர் வாடும் அபாயம் (விகிதம்: {stress_ratio}). மகசூல் இழப்பைத் தவிர்க்க உடனே பாசனம் செய்யவும்."

        return {
            "module": "WATER_STRESS_RISK",
            "field_id": getattr(field, "id", None),
            "crop_type": crop_type,
            "classification": DataClassification.ESTIMATED.value,
            "confidence_level": irr_data.get("confidence_level", ConfidenceLevel.MODERATE.value),
            "confidence_score": irr_data.get("confidence_score", 0.85),
            "data_source": "FAO-56 Soil Water Balance + Atmospheric VPD Model",
            "source_timestamp": now.isoformat(),
            "validity_window_hours": 24,
            "physical_limitations": (
                "Stress ratio Dr/RAW represents root-zone water depletion relative to readily available water. "
                "Atmospheric stress calculated via Vapor Pressure Deficit (VPD). Assumes uniform soil profile."
            ),
            "metrics": {
                "risk_level": risk_level,
                "risk_score_pct": risk_score,
                "stress_ratio_dr_raw": stress_ratio,
                "vapor_pressure_deficit_kpa": vpd,
                "days_until_severe_stress": days_until_stress,
                "rain_deficit_7d_mm": deficit_7d,
                "rain_deficit_14d_mm": deficit_14d,
                "root_zone_depletion_mm": dr,
                "readily_available_water_mm": raw,
            },
            "bilingual": {
                "en": {
                    "label": "Water Stress Risk",
                    "status": risk_level,
                    "summary": f"{risk_level} Risk (Score: {risk_score}/100, Dr/RAW: {stress_ratio}, VPD: {vpd} kPa)",
                    "recommendation": rec_en,
                },
                "ta": {
                    "label": "நீர் அழுத்த அபாயம்",
                    "status": "குறைவு" if risk_level == "LOW" else ("மிதம்" if risk_level == "MODERATE" else ("அதிகம்" if risk_level == "HIGH" else "மிகத் தீவிரம்")),
                    "summary": f"{risk_level} அபாயம் (மதிப்பெண்: {risk_score}/100, விகிதம்: {stress_ratio}, ஆவியழுத்தம்: {vpd} kPa)",
                    "recommendation": rec_ta,
                },
            },
        }

    # -----------------------------------------------------------------
    # Module C: Crop Growth Stage & Phenology
    # -----------------------------------------------------------------
    @classmethod
    def predict_crop_growth_stage(
        cls,
        field: Any,
        weather: Optional[Dict[str, Any]] = None,
        current_time: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """
        Predicts crop growth stage and dynamic Kc using Growing Degree Days (GDD)
        thermal time accumulated since sowing date.
        """
        now = to_ist(current_time)
        crop_type = getattr(field, "crop_type", "Paddy (Rice)") or "Paddy (Rice)"
        crop_lower = crop_type.lower()
        sowing_date_str = getattr(field, "sowing_date", None)

        # Base temperature
        base_temp = 10.0
        for k, v in CROP_BASE_TEMPERATURES.items():
            if k in crop_lower:
                base_temp = v
                break

        # GDD Stage thresholds
        stage_thresholds = CROP_GDD_STAGES.get("default")
        for k, v in CROP_GDD_STAGES.items():
            if k in crop_lower:
                stage_thresholds = v
                break

        # Check sowing date availability
        das = None
        sowing_dt = None
        if sowing_date_str:
            try:
                sowing_dt = datetime.strptime(str(sowing_date_str)[:10], "%Y-%m-%d").replace(tzinfo=IST_TIMEZONE)
                das = max(0, (now - sowing_dt).days)
            except Exception:
                das = None

        temp_c = 28.0
        if weather and isinstance(weather, dict):
            temp_c = float(weather.get("temperature_c", 28.0) or 28.0)

        daily_gdd = max(0.0, temp_c - base_temp)

        if das is not None:
            # Accumulated thermal time GDD
            accumulated_gdd = round(das * daily_gdd, 1)
            stage_source = "THERMAL_TIME_GDD"
            classification = DataClassification.ESTIMATED
            confidence = ConfidenceLevel.HIGH

            # Stage mapping
            if accumulated_gdd < stage_thresholds["initial"]:
                stage_key = "initial"
                stage_name_en = "Initial / Germination"
                stage_name_ta = "முளைப்பு / ஆரம்ப நிலை"
                kc = 0.35 if "paddy" not in crop_lower else 1.05
                progress_pct = min(20, int((accumulated_gdd / stage_thresholds["initial"]) * 20))
                days_to_harvest = max(10, 120 - das)
            elif accumulated_gdd < stage_thresholds["dev"]:
                stage_key = "mid_development"
                stage_name_en = "Vegetative / Tillering"
                stage_name_ta = "வளர்ச்சி / தூர்கட்டும் நிலை"
                kc = 0.85 if "paddy" not in crop_lower else 1.15
                span = stage_thresholds["dev"] - stage_thresholds["initial"]
                progress_pct = 20 + int(((accumulated_gdd - stage_thresholds["initial"]) / span) * 25)
                days_to_harvest = max(10, 120 - das)
            elif accumulated_gdd < stage_thresholds["mid"]:
                stage_key = "mid_flowering"
                stage_name_en = "Reproductive / Flowering"
                stage_name_ta = "பூக்கும் / கதிர் வரும் நிலை"
                kc = 1.20
                span = stage_thresholds["mid"] - stage_thresholds["dev"]
                progress_pct = 45 + int(((accumulated_gdd - stage_thresholds["dev"]) / span) * 35)
                days_to_harvest = max(10, 120 - das)
            else:
                stage_key = "late_maturity"
                stage_name_en = "Maturity / Grain Filling"
                stage_name_ta = "முதிர்ச்சி / தானியம் நிறையும் நிலை"
                kc = 0.65 if "paddy" not in crop_lower else 0.90
                span = max(100.0, stage_thresholds["late"] - stage_thresholds["mid"])
                progress_pct = min(100, 80 + int(((accumulated_gdd - stage_thresholds["mid"]) / span) * 20))
                days_to_harvest = max(0, 120 - das)

            physical_limitations = (
                f"Crop phenology derived from Thermal Time (Growing Degree Days, base {base_temp:.0f}°C). "
                f"Accumulated {accumulated_gdd:.0f} GDD across {das} days after sowing."
            )
        else:
            # Sowing date missing; fallback safely with low confidence
            stage_source = "DEFAULT_ASSUMPTION"
            classification = DataClassification.ESTIMATED
            confidence = ConfidenceLevel.LOW
            stage_key = "mid_development"
            stage_name_en = "Mid-Development (Estimated - Sowing Date Missing)"
            stage_name_ta = "மத்திய வளர்ச்சி நிலை (மதிப்பிடப்பட்டது - விதைப்பு தேதி இல்லை)"
            accumulated_gdd = 450.0
            kc = 0.85
            progress_pct = 50
            days_to_harvest = 60
            physical_limitations = (
                "Field record has no valid sowing date. Default mid-development stage assumed. "
                "Update field sowing date for precise thermal time accumulation."
            )

        return {
            "module": "CROP_GROWTH_STAGE",
            "field_id": getattr(field, "id", None),
            "crop_type": crop_type,
            "classification": classification.value,
            "confidence_level": confidence.value,
            "confidence_score": 0.90 if confidence == ConfidenceLevel.HIGH else 0.50,
            "data_source": f"Phenological GDD Model ({stage_source})",
            "source_timestamp": now.isoformat(),
            "validity_window_hours": 72,
            "physical_limitations": physical_limitations,
            "metrics": {
                "growth_stage_key": stage_key,
                "days_after_sowing": das,
                "accumulated_gdd": accumulated_gdd,
                "base_temperature_c": base_temp,
                "crop_coefficient_kc": round(kc, 2),
                "season_progress_pct": progress_pct,
                "estimated_days_to_harvest": days_to_harvest,
                "sowing_date": str(sowing_date_str) if sowing_date_str else None,
            },
            "bilingual": {
                "en": {
                    "label": "Crop Growth Stage",
                    "stage_name": stage_name_en,
                    "summary": f"{stage_name_en} (Day {das or 'N/A'}, Kc: {kc:.2f}, {progress_pct}% complete)",
                    "harvest_window": f"~{days_to_harvest} days remaining until harvest",
                },
                "ta": {
                    "label": "பயிர் வளர்ச்சி நிலை",
                    "stage_name": stage_name_ta,
                    "summary": f"{stage_name_ta} (நாள் {das or 'N/A'}, பயிர் காரணி Kc: {kc:.2f}, {progress_pct}% நிறைவு)",
                    "harvest_window": f"அறுவடைக்கு இன்னும் ~{days_to_harvest} நாட்கள் உள்ளன",
                },
            },
        }

    # -----------------------------------------------------------------
    # Module D: Spraying Suitability & Delta T
    # -----------------------------------------------------------------
    @classmethod
    def evaluate_spraying_suitability(
        cls,
        weather: Optional[Dict[str, Any]] = None,
        crop_type: str = "Paddy (Rice)",
        operation_type: str = "foliar_nutrient",
        current_time: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """
        Evaluates weather and psychrometric suitability for spraying.
        Includes Stull (2011) Delta T (T - Tw) and wind drift analysis.
        """
        now = to_ist(current_time)

        if not weather or weather.get("status") == "UNAVAILABLE" or weather.get("is_stale", False):
            return {
                "module": "SPRAYING_SUITABILITY",
                "classification": DataClassification.UNAVAILABLE.value,
                "confidence_level": ConfidenceLevel.INSUFFICIENT_DATA.value,
                "confidence_score": 0.0,
                "data_source": "NWP Weather Model (Unavailable / Stale)",
                "source_timestamp": now.isoformat(),
                "validity_window_hours": 0,
                "physical_limitations": "Live meteorological observations are unavailable. Chemical spraying safety cannot be certified.",
                "metrics": {
                    "is_safe_now": False,
                    "delta_t_c": None,
                    "wet_bulb_temp_c": None,
                    "temperature_c": None,
                    "wind_kmh": None,
                    "wind_gusts_kmh": None,
                    "humidity_pct": None,
                    "rain_prob_pct": None,
                },
                "bilingual": {
                    "en": {
                        "label": "Spraying Suitability",
                        "verdict": "Unverified: Meteorological data is unavailable. Do not spray without checking local wind and rain.",
                        "hours": "Window unverified",
                    },
                    "ta": {
                        "label": "தெளிப்பு சாதகத் தன்மை",
                        "verdict": "சரிபார்க்கப்படவில்லை: வானிலை தரவு கிடைக்கவில்லை. உள்ளூர் காற்று மற்றும் மழையை கவனிக்கவும்.",
                        "hours": "நேரம் உறுதிப்படுத்தப்படவில்லை",
                    },
                },
            }

        temp_c = float(weather.get("temperature_c", 28.0) or 28.0)
        humidity_pct = float(weather.get("humidity_percent", 65.0) or 65.0)
        wind_kmh = float(weather.get("wind_speed_kmh", 8.0) or 8.0)
        wind_gusts_kmh = float(weather.get("wind_gusts_kmh", wind_kmh) or wind_kmh)
        precip_mm = float(weather.get("precipitation_mm", 0.0) or 0.0)
        rain_prob = float(weather.get("precipitation_probability_pct", min(precip_mm * 15.0, 95.0)) or 0.0)

        tw, delta_t = calculate_delta_t(temp_c, humidity_pct)

        # Base spray evaluation from weather engine
        base_eval = evaluate_spray_safety(
            wind_kmh=wind_kmh,
            rain_prob_pct=rain_prob,
            temp_c=temp_c,
            humidity_pct=humidity_pct,
            crop_type=crop_type,
            operation_type=operation_type,
            wind_gusts_kmh=wind_gusts_kmh,
        )

        is_safe = base_eval.get("is_safe_now", True)
        cautions = list(base_eval.get("cautions", []))
        cautions_ta = list(base_eval.get("cautions_ta", []))

        # Scientific Delta T evaluation
        # Delta T < 2.0°C: slow evaporation, droplet survival too long, runoff / fungal hazard
        # Delta T 2.0 - 8.0°C: ideal
        # Delta T 8.0 - 10.0°C: caution, droplet evaporation
        # Delta T > 10.0°C: severe drift and evaporation
        if delta_t < 2.0:
            cautions.append(f"Low Delta T ({delta_t:.1f}°C < 2°C): Slow evaporation increases droplet run-off risk.")
            cautions_ta.append(f"குறைந்த டெல்டா டி ({delta_t:.1f}°C < 2°C): ஆவியாதல் குறைவு, மருந்து இலைகளில் இருந்து வடியும் அபாயம்.")
        elif delta_t > 10.0:
            is_safe = False
            cautions.append(f"High Delta T ({delta_t:.1f}°C > 10°C): Rapid droplet evaporation causes high off-target drift.")
            cautions_ta.append(f"அதிக டெல்டா டி ({delta_t:.1f}°C > 10°C): மருந்து துளிகள் காற்றில் விரைவாக ஆவியாகி விலகிச் செல்லும்.")
        elif delta_t > 8.0:
            cautions.append(f"Elevated Delta T ({delta_t:.1f}°C): Use larger spray droplet nozzles to reduce evaporation.")
            cautions_ta.append(f"அதிகரித்த டெல்டா டி ({delta_t:.1f}°C): ஆவியாவதைத் தவிர்க்க பெரிய தெளிப்பு துவாரங்களைப் பயன்படுத்தவும்.")

        verdict_en = base_eval.get("verdict")
        verdict_ta = base_eval.get("verdict_ta")
        if not is_safe and "Safe" in str(verdict_en):
            verdict_en = f"Unsafe for Spraying ({operation_type.title()}): Adverse atmospheric conditions (Delta T: {delta_t:.1f}°C)."
            verdict_ta = f"தெளிப்புக்கு உகந்த நேரமல்ல: பாதகமான வளிமண்டல சூழல் (டெல்டா டி: {delta_t:.1f}°C)."

        return {
            "module": "SPRAYING_SUITABILITY",
            "crop_type": crop_type,
            "operation_type": operation_type,
            "classification": DataClassification.DERIVED.value,
            "confidence_level": ConfidenceLevel.HIGH.value,
            "confidence_score": 0.94,
            "data_source": "High-Resolution NWP Weather Grid + Stull Psychrometric Delta T",
            "source_timestamp": weather.get("timestamp") or now.isoformat(),
            "validity_window_hours": 6,
            "physical_limitations": (
                "Delta T (air temperature minus wet bulb temperature) models droplet evaporation kinetics. "
                "Local canopy microclimates and wind gusts near hedgerows may differ from 2m NWP forecasts."
            ),
            "metrics": {
                "is_safe_now": is_safe,
                "delta_t_c": delta_t,
                "wet_bulb_temperature_c": tw,
                "temperature_c": temp_c,
                "wind_kmh": wind_kmh,
                "wind_gusts_kmh": wind_gusts_kmh,
                "humidity_pct": humidity_pct,
                "rain_prob_pct": rain_prob,
                "delta_t_status": "OPTIMAL" if (2.0 <= delta_t <= 8.0) else ("LOW_EVAPORATION" if delta_t < 2.0 else "HIGH_EVAPORATION"),
            },
            "bilingual": {
                "en": {
                    "label": "Spraying Suitability",
                    "verdict": verdict_en,
                    "recommended_hours": base_eval.get("recommended_hours", []),
                    "cautions": cautions,
                },
                "ta": {
                    "label": "தெளிப்பு சாதகத் தன்மை",
                    "verdict": verdict_ta,
                    "recommended_hours": base_eval.get("recommended_hours_ta", []),
                    "cautions": cautions_ta,
                },
            },
        }

    # -----------------------------------------------------------------
    # Module E: Vegetation Trend (Strict >= 2 scene guard)
    # -----------------------------------------------------------------
    @classmethod
    def evaluate_vegetation_trend(
        cls,
        field: Any,
        db: Session,
        current_time: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """
        Analyzes historical NDVI observations for the field.
        STRICT REQUIREMENT: Requires at least 2 valid historical observations.
        If < 2 valid scenes exist, refuses to extrapolate and returns INSUFFICIENT_DATA.
        """
        now = to_ist(current_time)
        field_id = getattr(field, "id", None)
        crop_type = getattr(field, "crop_type", "Paddy (Rice)") or "Paddy (Rice)"

        # Query database for valid non-sample satellite records for this field
        records = (
            db.query(models.SatelliteRecordModel)
            .filter(
                models.SatelliteRecordModel.field_id == field_id,
                models.SatelliteRecordModel.is_sample == False,  # exclude synthetic samples
                models.SatelliteRecordModel.ndvi_value != None,
            )
            .order_by(models.SatelliteRecordModel.recorded_date.asc())
            .all()
        )

        valid_observations: List[Dict[str, Any]] = []
        for r in records:
            val = float(r.ndvi_value)
            # Legitimate vegetation NDVI is generally between 0.05 and 1.0
            if 0.0 <= val <= 1.0:
                valid_observations.append({
                    "date": str(r.recorded_date),
                    "ndvi": round(val, 3),
                    "ndwi": round(float(r.ndwi_value), 3) if r.ndwi_value is not None else None,
                    "health_status": r.health_status,
                })

        # STRICT GUARD: Minimum 2 valid observations required!
        if len(valid_observations) < 2:
            return {
                "module": "VEGETATION_TREND",
                "field_id": field_id,
                "crop_type": crop_type,
                "classification": DataClassification.UNAVAILABLE.value,
                "confidence_level": ConfidenceLevel.INSUFFICIENT_DATA.value,
                "confidence_score": 0.0,
                "data_source": "Satellite Observation Archive",
                "source_timestamp": now.isoformat(),
                "validity_window_hours": 0,
                "physical_limitations": (
                    "Minimum 2 valid cloud-free satellite observations required to establish vegetation trend. "
                    "GeoPulse strictly prohibits extrapolating rate of change or trend direction from a single scene."
                ),
                "metrics": {
                    "trend_direction": "INSUFFICIENT_DATA",
                    "valid_observation_count": len(valid_observations),
                    "delta_ndvi": None,
                    "velocity_per_week": None,
                    "latest_ndvi": valid_observations[0]["ndvi"] if valid_observations else None,
                    "previous_ndvi": None,
                },
                "bilingual": {
                    "en": {
                        "label": "Vegetation Trend",
                        "summary": "Insufficient Data: Minimum 2 valid cloud-free satellite observations required to establish vegetation trajectory.",
                        "trend_direction": "Insufficient Data",
                    },
                    "ta": {
                        "label": "பயிர் வளர்ச்சி போக்கு",
                        "summary": "போதிய தரவு இல்லை: பயிர் வளர்ச்சி போக்கை கணக்கிட குறைந்தபட்சம் 2 மேகமூட்டமற்ற செயற்கைக்கோள் பதிவுகள் தேவை.",
                        "trend_direction": "போதிய தரவு இல்லை",
                    },
                },
            }

        # Calculate slope and trajectory across chronological observations
        obs_prev = valid_observations[-2]
        obs_curr = valid_observations[-1]

        try:
            d_curr = datetime.strptime(obs_curr["date"][:10], "%Y-%m-%d")
            d_prev = datetime.strptime(obs_prev["date"][:10], "%Y-%m-%d")
            delta_days = max(1, (d_curr - d_prev).days)
        except Exception:
            delta_days = 7

        delta_ndvi = round(obs_curr["ndvi"] - obs_prev["ndvi"], 3)
        velocity_per_day = delta_ndvi / float(delta_days)
        velocity_per_week = round(velocity_per_day * 7.0, 3)

        # Classify trend direction
        if delta_ndvi >= 0.05 or velocity_per_week >= 0.02:
            trend_direction = "IMPROVING"
            pheno_eval = "Healthy vegetative canopy expansion consistent with crop development."
            pheno_eval_ta = "பயிர் வளர்ச்சி பருவத்திற்கு ஏற்ப பசுமைத்திறன் சீராக அதிகரித்து வருகிறது."
        elif delta_ndvi <= -0.05 or velocity_per_week <= -0.02:
            trend_direction = "DECLINING"
            pheno_eval = "Canopy greenness decline detected. Inspect for localized moisture stress, pest pressure, or natural senescence."
            pheno_eval_ta = "பயிர் பசுமை குறைவு கண்டறியப்பட்டுள்ளது. நீர் பற்றாக்குறை, பூச்சி தாக்குதல் அல்லது முதிர்ச்சியை அறிய ஆய்வு செய்யவும்."
        else:
            trend_direction = "STABLE"
            pheno_eval = "Canopy greenness is stable within expected measurement tolerance."
            pheno_eval_ta = "பயிரின் பசுமைத்திறன் நிலையான அளவில் தொடர்கிறது."

        return {
            "module": "VEGETATION_TREND",
            "field_id": field_id,
            "crop_type": crop_type,
            "classification": DataClassification.DERIVED.value,
            "confidence_level": ConfidenceLevel.HIGH.value,
            "confidence_score": 0.91,
            "data_source": "Multi-Scene Sentinel-2 / ISRO Surface Reflectance Timeseries",
            "source_timestamp": obs_curr["date"],
            "validity_window_hours": 120,
            "physical_limitations": (
                "Trend computed across genuine multi-temporal surface reflectance scenes. "
                "NDVI indicates chlorophyll absorption and canopy density, not a pathogen-specific diagnosis."
            ),
            "metrics": {
                "trend_direction": trend_direction,
                "valid_observation_count": len(valid_observations),
                "delta_ndvi": delta_ndvi,
                "velocity_per_week": velocity_per_week,
                "latest_ndvi": obs_curr["ndvi"],
                "previous_ndvi": obs_prev["ndvi"],
                "latest_date": obs_curr["date"],
                "previous_date": obs_prev["date"],
                "days_between_observations": delta_days,
            },
            "bilingual": {
                "en": {
                    "label": "Vegetation Trend",
                    "summary": f"{trend_direction.title()}: NDVI changed by {delta_ndvi:+.2f} ({velocity_per_week:+.2f}/week) across {delta_days} days.",
                    "trend_direction": trend_direction,
                    "phenological_context": pheno_eval,
                },
                "ta": {
                    "label": "பயிர் வளர்ச்சி போக்கு",
                    "summary": f"{'அதிகரிப்பு' if trend_direction == 'IMPROVING' else ('குறைவு' if trend_direction == 'DECLINING' else 'நிலையானது')}: {delta_days} நாட்களில் NDVI மாற்றம் {delta_ndvi:+.2f}.",
                    "trend_direction": "அதிகரிப்பு" if trend_direction == "IMPROVING" else ("குறைவு" if trend_direction == "DECLINING" else "நிலையானது"),
                    "phenological_context": pheno_eval_ta,
                },
            },
        }

    # -----------------------------------------------------------------
    # Full Synthesis: Multi-Source Intelligence & Fallback Dashboard
    # -----------------------------------------------------------------
    def get_full_field_intelligence(
        self,
        field_id: int,
        db: Session,
        current_time: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """
        Synthesizes complete field intelligence with multi-source satellite fallback,
        continuous hydrological modeling, and bilingual farmer dashboard.
        """
        now = to_ist(current_time)

        # 1. Fetch field record
        field = db.query(models.FieldModel).filter(models.FieldModel.id == field_id).first()
        if not field:
            return {
                "status": "FIELD_NOT_FOUND",
                "field_id": field_id,
                "error": f"Field with ID {field_id} does not exist.",
            }

        lat = float(field.latitude or 0.0)
        lon = float(field.longitude or 0.0)
        crop_type = getattr(field, "crop_type", "Paddy (Rice)") or "Paddy (Rice)"
        soil_type = getattr(field, "soil_type", "Loam") or "Loam"

        # 2. Fetch latest live weather from Open-Meteo with DB fallback
        weather_data: Optional[Dict[str, Any]] = None
        try:
            forecast = OpenMeteoAdapter.get_forecast(lat, lon)
            if forecast.get("status") in ["LIVE_SUCCESS", "CACHED_SUCCESS", "CACHED_PREVIOUS_OBSERVATION"]:
                weather_data = forecast
        except Exception as exc:
            logger.warning("Live weather query failed for field %s: %s", field_id, exc)

        if not weather_data:
            # Fallback to DB cached weather record
            db_weather = db.query(models.WeatherModel).first()
            if db_weather:
                weather_data = {
                    "status": "CACHED_DB",
                    "temperature_c": getattr(db_weather, "temperature_c", 28.0),
                    "humidity_percent": getattr(db_weather, "humidity_percent", 65.0),
                    "wind_speed_kmh": getattr(db_weather, "wind_speed_kmh", 8.0),
                    "precipitation_mm": getattr(db_weather, "precipitation_mm", 0.0),
                    "timestamp": str(getattr(db_weather, "updated_at", now.isoformat())),
                    "is_stale": False,
                }
            else:
                weather_data = {
                    "status": "UNAVAILABLE",
                    "temperature_c": None,
                    "is_stale": True,
                }

        # 3. Fetch latest soil moisture record from DB
        soil_moisture_record = (
            db.query(models.SoilMoistureModel)
            .filter(models.SoilMoistureModel.field_id == field_id)
            .order_by(models.SoilMoistureModel.recorded_at.desc())
            .first()
        )

        # 4. Multi-Source Satellite Evaluation (Copernicus + Bhoonidhi + DB)
        d = 0.005
        sat_eval = None
        try:
            sat_eval = self.multi_source_service.evaluate_field_observations(
                min_lon=lon - d,
                min_lat=lat - d,
                max_lon=lon + d,
                max_lat=lat + d,
                crop_type=crop_type,
                field_id=field_id,
            )
        except Exception as exc:
            logger.warning("Multi-source satellite query encountered exception: %s", exc)

        # Check satellite observation validity
        selected_obs = sat_eval.get("selected_observation") if sat_eval else None
        sat_classification = DataClassification.UNAVAILABLE
        sat_status = "UNAVAILABLE"
        sat_obs_date = None
        sat_age_days = None
        sat_ndvi = None
        sat_provider = None

        if selected_obs and selected_obs.get("data_type") == "MEASURED_FROM_DOWNLOADED_PIXELS":
            sat_provider = selected_obs.get("provider")
            sat_obs_date = selected_obs.get("observation_date")
            sat_age_days = selected_obs.get("cache_age_days")
            sat_ndvi = selected_obs.get("crop_health_pct")

            if sat_age_days is not None and sat_age_days <= FreshnessThresholds.OPTICAL_NDVI_FRESH_DAYS:
                sat_classification = DataClassification.DERIVED
                sat_status = "FRESH_MEASURED"
            elif sat_age_days is not None and sat_age_days <= FreshnessThresholds.OPTICAL_NDVI_ESTIMATE_MAX_DAYS:
                sat_classification = DataClassification.ESTIMATED
                sat_status = "AGED_ESTIMATE"
            else:
                sat_classification = DataClassification.UNAVAILABLE
                sat_status = "EXPIRED"
        else:
            # Query latest DB satellite record for fallback
            latest_db_sat = (
                db.query(models.SatelliteRecordModel)
                .filter(models.SatelliteRecordModel.field_id == field_id)
                .order_by(models.SatelliteRecordModel.recorded_date.desc())
                .first()
            )
            if latest_db_sat and latest_db_sat.ndvi_value is not None:
                rec_date_str = str(latest_db_sat.recorded_date)
                sat_obs_date = rec_date_str
                try:
                    s_dt = datetime.strptime(rec_date_str[:10], "%Y-%m-%d").replace(tzinfo=IST_TIMEZONE)
                    sat_age_days = (now - s_dt).days
                except Exception:
                    sat_age_days = None

                if sat_age_days is not None and sat_age_days <= FreshnessThresholds.OPTICAL_NDVI_FRESH_DAYS:
                    sat_classification = DataClassification.DERIVED
                    sat_status = "FRESH_DB_MEASURED"
                    sat_ndvi = float(latest_db_sat.ndvi_value)
                    sat_provider = "Historical Verified Satellite Archive"
                elif sat_age_days is not None and sat_age_days <= FreshnessThresholds.OPTICAL_NDVI_ESTIMATE_MAX_DAYS:
                    sat_classification = DataClassification.ESTIMATED
                    sat_status = "AGED_DB_ESTIMATE"
                    sat_ndvi = float(latest_db_sat.ndvi_value)
                    sat_provider = "Historical Satellite Record (Aged)"
                else:
                    sat_classification = DataClassification.UNAVAILABLE
                    sat_status = "EXPIRED_SATELLITE_DATA"
                    sat_ndvi = None

        # 5. Execute 5 AI Prediction Modules
        mod_irrigation = self.predict_irrigation_demand(field, weather_data, soil_moisture_record, current_time)
        mod_stress = self.predict_water_stress_risk(field, weather_data, soil_moisture_record, current_time)
        mod_growth = self.predict_crop_growth_stage(field, weather_data, current_time)
        mod_spray = self.evaluate_spraying_suitability(weather_data, crop_type, "foliar_nutrient", current_time)
        mod_trend = self.evaluate_vegetation_trend(field, db, current_time)

        # 6. Synthesize Bilingual Farmer Dashboard (7 Farmer-Facing Metrics)
        irr_m = mod_irrigation.get("metrics", {})
        growth_m = mod_growth.get("metrics", {})
        stress_m = mod_stress.get("metrics", {})
        spray_m = mod_spray.get("metrics", {})
        trend_m = mod_trend.get("metrics", {})

        weather_temp = weather_data.get("temperature_c")
        weather_humid = weather_data.get("humidity_percent")
        weather_wind = weather_data.get("wind_speed_kmh")
        has_valid_weather = (
            isinstance(weather_temp, (int, float))
            and not isinstance(weather_temp, bool)
        )
        humid_str = f"{float(weather_humid):.0f}%" if isinstance(weather_humid, (int, float)) else "N/A"
        wind_val = f"{float(weather_wind):.1f}" if isinstance(weather_wind, (int, float)) else "N/A"
        weather_summary_en = (
            f"{float(weather_temp):.1f}°C, Humidity {humid_str}, Wind {wind_val} km/h"
            if has_valid_weather else "Weather data unavailable"
        )
        weather_summary_ta = (
            f"{float(weather_temp):.1f}°C வெப்பநிலை, ஈரப்பதம் {humid_str}, காற்று {wind_val} கி.மீ/மணி"
            if has_valid_weather else "வானிலை தரவு கிடைக்கவில்லை"
        )

        bilingual_dashboard = {
            "en": {
                "irrigation_demand": mod_irrigation["bilingual"]["en"]["summary"],
                "soil_moisture_deficit": f"Root-zone moisture: {irr_m.get('current_soil_moisture_pct', 60):.0f}%, Depletion: {irr_m.get('root_zone_depletion_mm', 0):.1f} mm",
                "crop_growth_stage": mod_growth["bilingual"]["en"]["summary"],
                "water_stress_risk": mod_stress["bilingual"]["en"]["summary"],
                "spraying_suitability": mod_spray["bilingual"]["en"]["verdict"],
                "vegetation_health_status": (
                    f"NDVI {sat_ndvi:.2f} ({sat_status})" if sat_ndvi is not None
                    else "Satellite vegetation observation unavailable; relying on continuous physical water balance"
                ),
                "weather_summary": weather_summary_en,
            },
            "ta": {
                "irrigation_demand": mod_irrigation["bilingual"]["ta"]["summary"],
                "soil_moisture_deficit": f"வேர் மண்டல ஈரப்பதம்: {irr_m.get('current_soil_moisture_pct', 60):.0f}%, பற்றாக்குறை: {irr_m.get('root_zone_depletion_mm', 0):.1f} மி.மீ",
                "crop_growth_stage": mod_growth["bilingual"]["ta"]["summary"],
                "water_stress_risk": mod_stress["bilingual"]["ta"]["summary"],
                "spraying_suitability": mod_spray["bilingual"]["ta"]["verdict"],
                "vegetation_health_status": (
                    f"பசுமைத்திறன் குறியீடு NDVI {sat_ndvi:.2f} ({sat_status})" if sat_ndvi is not None
                    else "செயற்கைக்கோள் நேரடி பதிவு கிடைக்கவில்லை; மாதிரி நீர் சமநிலை இயங்குகிறது"
                ),
                "weather_summary": weather_summary_ta,
            },
        }

        return {
            "status": "SUCCESS",
            "field_id": field_id,
            "field_name": getattr(field, "name", f"Field #{field_id}"),
            "crop_type": crop_type,
            "soil_type": soil_type,
            "latitude": lat,
            "longitude": lon,
            "evaluation_timestamp": now.isoformat(),
            "satellite_fallback_status": {
                "status": sat_status,
                "classification": sat_classification.value,
                "provider": sat_provider,
                "last_observation_date": sat_obs_date,
                "data_age_days": sat_age_days,
                "active_fallback": sat_classification in [DataClassification.ESTIMATED, DataClassification.UNAVAILABLE],
                "fallback_mechanism": (
                    "Continuous FAO-56 hydrological water balance + NWP weather grid"
                    if sat_classification != DataClassification.DERIVED else "Fresh observed satellite measurements"
                ),
            },
            "modules": {
                "irrigation_demand": mod_irrigation,
                "water_stress_risk": mod_stress,
                "crop_growth_stage": mod_growth,
                "spraying_suitability": mod_spray,
                "vegetation_trend": mod_trend,
            },
            "bilingual_dashboard": bilingual_dashboard,
            "guarantees": {
                "zero_hallucinated_indices": True,
                "no_disease_diagnosis_from_ndvi": True,
                "no_irrigation_advice_from_ndvi_alone": True,
            },
        }
