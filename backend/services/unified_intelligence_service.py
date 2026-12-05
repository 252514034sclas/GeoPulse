"""
GeoPulse — Unified AI-First Agricultural Intelligence Layer.

Centralizes all agricultural data resolution, missing-data fallback hierarchies,
information-type classification, uncertainty calibration, structured farmer
recommendations, and contextual AI advisory reasoning across endpoints.

Core principle:
    No dead ends. No fabricated measurements.
    Never silently substitute one source for another.
    Never present an AI inference or model estimate as a physical measurement.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

import models
from adapters.agmarknet_adapter import AgmarknetAdapter
from adapters.nasa_power_adapter import NasaPowerAdapter
from adapters.open_meteo_adapter import OpenMeteoAdapter
from services.agri_knowledge_service import AgriculturalKnowledgeService
from services.agricultural_prediction_engine import (
    AgriculturalPredictionEngine,
    CROP_BASE_TEMPERATURES,
    IST_TIMEZONE,
)
from services.fertilizer_calculator import calculate_fertilizer_dosage
from services.irrigation_engine import IrrigationEngine
from services.land_validation_service import LandValidationService
from services.weather_engine import evaluate_spray_safety

logger = logging.getLogger("geopulse.unified_intelligence")


class InformationType(str, Enum):
    MEASURED = "MEASURED"
    OBSERVED = "OBSERVED"
    PROVIDER_FORECAST = "PROVIDER_FORECAST"
    MODEL_ESTIMATED = "MODEL_ESTIMATED"
    AI_INFERRED = "AI_INFERRED"
    HISTORICAL = "HISTORICAL"
    USER_REPORTED = "USER_REPORTED"
    UNKNOWN = "UNKNOWN"


_CONFIDENCE_ORDER = ("VERY_LOW", "LOW", "MODERATE", "HIGH")

# Regional monthly baseline climatology (South India / Tamil Nadu reference)
# Used ONLY at Tier 4 weather fallback when live NWP, secondary providers, and DB cache are unavailable.
_REGIONAL_CLIMATOLOGY_BY_MONTH: Dict[int, Dict[str, float]] = {
    1: {"temp_c": 25.5, "humidity_pct": 72.0, "precip_mm": 0.4, "wind_kmh": 10.5, "et0_mm": 3.6},
    2: {"temp_c": 27.0, "humidity_pct": 66.0, "precip_mm": 0.3, "wind_kmh": 11.0, "et0_mm": 4.2},
    3: {"temp_c": 29.5, "humidity_pct": 62.0, "precip_mm": 0.4, "wind_kmh": 11.5, "et0_mm": 5.0},
    4: {"temp_c": 32.0, "humidity_pct": 65.0, "precip_mm": 1.2, "wind_kmh": 12.0, "et0_mm": 5.6},
    5: {"temp_c": 33.0, "humidity_pct": 62.0, "precip_mm": 2.0, "wind_kmh": 13.5, "et0_mm": 5.8},
    6: {"temp_c": 31.5, "humidity_pct": 60.0, "precip_mm": 1.8, "wind_kmh": 16.0, "et0_mm": 5.4},
    7: {"temp_c": 30.5, "humidity_pct": 64.0, "precip_mm": 2.8, "wind_kmh": 15.0, "et0_mm": 4.9},
    8: {"temp_c": 30.0, "humidity_pct": 67.0, "precip_mm": 3.5, "wind_kmh": 13.5, "et0_mm": 4.7},
    9: {"temp_c": 29.5, "humidity_pct": 71.0, "precip_mm": 4.0, "wind_kmh": 11.5, "et0_mm": 4.4},
    10: {"temp_c": 28.0, "humidity_pct": 78.0, "precip_mm": 6.5, "wind_kmh": 10.0, "et0_mm": 3.8},
    11: {"temp_c": 26.5, "humidity_pct": 81.0, "precip_mm": 7.5, "wind_kmh": 10.5, "et0_mm": 3.4},
    12: {"temp_c": 25.5, "humidity_pct": 78.0, "precip_mm": 3.0, "wind_kmh": 11.0, "et0_mm": 3.3},
}

# Regional ICAR/TNAU yield scenario ranges (tonnes / ha) — explicitly model benchmarks, NOT measurements.
_YIELD_BENCHMARKS_TONNES_PER_HA: Dict[str, Dict[str, Any]] = {
    "paddy": {"low": 4.0, "expected": 5.5, "high": 6.4, "unit": "tonnes/ha", "ref": "ICAR-NRRI / TNAU Cauvery Delta"},
    "rice": {"low": 4.0, "expected": 5.5, "high": 6.4, "unit": "tonnes/ha", "ref": "ICAR-NRRI / TNAU Cauvery Delta"},
    "corn": {"low": 4.2, "expected": 5.8, "high": 7.2, "unit": "tonnes/ha", "ref": "ICAR-IIMR / TNAU Hybrid Maize"},
    "maize": {"low": 4.2, "expected": 5.8, "high": 7.2, "unit": "tonnes/ha", "ref": "ICAR-IIMR / TNAU Hybrid Maize"},
    "wheat": {"low": 3.4, "expected": 4.5, "high": 5.4, "unit": "tonnes/ha", "ref": "ICAR-IIWBR Benchmarks"},
    "soybean": {"low": 1.3, "expected": 1.9, "high": 2.5, "unit": "tonnes/ha", "ref": "ICAR-IISR Benchmarks"},
    "cotton": {"low": 1.6, "expected": 2.4, "high": 3.1, "unit": "tonnes/ha (seed cotton)", "ref": "ICAR-CICR / TNAU"},
    "sugarcane": {"low": 75.0, "expected": 100.0, "high": 120.0, "unit": "tonnes/ha (cane)", "ref": "ICAR-SBI / TNAU"},
    "groundnut": {"low": 1.5, "expected": 2.2, "high": 2.9, "unit": "tonnes/ha (pods)", "ref": "ICAR-DGR / TNAU"},
    "default": {"low": 2.0, "expected": 3.2, "high": 4.2, "unit": "tonnes/ha", "ref": "ICAR General Crop Benchmark"},
}

# Comparable historical market band fallback when both live feed and DB mandi rows are absent.
_COMPARABLE_MARKET_BANDS: Dict[str, Dict[str, Any]] = {
    "paddy": {"min": 2180.0, "modal": 2350.0, "max": 2650.0, "trend_pct": 1.2, "note": "MSP + comparable APMC reference"},
    "rice": {"min": 2180.0, "modal": 2350.0, "max": 2650.0, "trend_pct": 1.2, "note": "MSP + comparable APMC reference"},
    "maize": {"min": 2050.0, "modal": 2290.0, "max": 2480.0, "trend_pct": 0.8, "note": "Comparable feed-grade APMC reference"},
    "corn": {"min": 2050.0, "modal": 2290.0, "max": 2480.0, "trend_pct": 0.8, "note": "Comparable feed-grade APMC reference"},
    "wheat": {"min": 2275.0, "modal": 2550.0, "max": 2840.0, "trend_pct": 0.5, "note": "MSP + comparable APMC reference"},
    "cotton": {"min": 6700.0, "modal": 7150.0, "max": 7600.0, "trend_pct": 1.4, "note": "MSP medium/long staple reference"},
    "soybean": {"min": 4300.0, "modal": 4600.0, "max": 4950.0, "trend_pct": 0.6, "note": "Comparable oilseed APMC reference"},
    "groundnut": {"min": 5800.0, "modal": 6350.0, "max": 6900.0, "trend_pct": 0.9, "note": "Comparable oilseed APMC reference"},
    "sugarcane": {"min": 315.0, "modal": 340.0, "max": 365.0, "trend_pct": 0.0, "note": "Fair & Remunerative Price (FRP) reference / quintal"},
}


def _now_utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_iso(ts: Optional[str]) -> Optional[datetime]:
    if not ts:
        return None
    try:
        clean = str(ts).strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(clean)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _age_hours(dt_or_iso: Any) -> Optional[float]:
    if isinstance(dt_or_iso, datetime):
        dt = dt_or_iso if dt_or_iso.tzinfo else dt_or_iso.replace(tzinfo=timezone.utc)
    else:
        dt = _parse_iso(dt_or_iso)
    if dt is None:
        return None
    return max(0.0, (datetime.now(timezone.utc) - dt.astimezone(timezone.utc)).total_seconds() / 3600.0)


def _cap_confidence(level: str, score: float, max_level: str, max_score: float) -> Tuple[str, float]:
    """Ensure cascading fallback estimates cannot claim artificially high confidence."""
    lvl_idx = min(_CONFIDENCE_ORDER.index(level), _CONFIDENCE_ORDER.index(max_level))
    return _CONFIDENCE_ORDER[lvl_idx], round(min(score, max_score), 2)


def _crop_key(crop_type: Optional[str]) -> str:
    lower = (crop_type or "").lower()
    for key in ("paddy", "rice", "corn", "maize", "wheat", "soybean", "cotton", "sugarcane", "groundnut", "peanut"):
        if key in lower:
            return "corn" if key == "maize" else ("groundnut" if key == "peanut" else key)
    return "default"


def _parse_payload(obs: Optional[models.FarmerObservationModel]) -> Dict[str, Any]:
    if obs is None or not obs.payload_json:
        return {}
    try:
        parsed = json.loads(obs.payload_json)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def build_variable_assessment(
    *,
    variable: str,
    value: Any,
    display_value: str,
    unit: str,
    information_type: InformationType,
    source: str,
    timestamp: Optional[str],
    estimation_method: str,
    confidence_level: str,
    confidence_score: float,
    fallback_level: int,
    assumptions: List[str],
    caveats: List[str],
    farmer_message: str,
    minimum_info_needed: List[str],
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Standardized telemetry/variable wrapper preserving provenance and uncertainty."""
    data = {
        "variable": variable,
        "value": value,
        "display_value": display_value,
        "unit": unit,
        "information_type": information_type.value,
        "source": source,
        "timestamp": timestamp or _now_utc_iso(),
        "estimation_method": estimation_method,
        "confidence_level": confidence_level,
        "confidence_score": round(confidence_score, 2),
        "fallback_level": fallback_level,
        "assumptions": assumptions,
        "caveats": caveats,
        "farmer_message": farmer_message,
        "minimum_info_needed": minimum_info_needed,
    }
    if extra:
        data.update(extra)
    logger.info(
        "[UnifiedAI] variable=%s info_type=%s tier=%s confidence=%s(%.2f) source=%s",
        variable, information_type.value, fallback_level, confidence_level, confidence_score, source,
    )
    return data


def build_recommendation(
    *,
    domain: str,
    action: str,
    reason: str,
    timing: str,
    estimated_quantity: Optional[str],
    expected_benefit: str,
    risks_and_conditions: str,
    confidence_level: str,
    confidence_score: float,
    information_type: InformationType,
    sources_used: List[str],
    assumptions: List[str],
    minimum_info_needed: List[str],
    farmer_message: str,
    provisional: bool = False,
) -> Dict[str, Any]:
    """Structured recommendation contract across every GeoPulse decision screen."""
    return {
        "domain": domain,
        "action": action,
        "reason": reason,
        "timing": timing,
        "estimated_quantity": estimated_quantity,
        "expected_benefit": expected_benefit,
        "risks_and_conditions": risks_and_conditions,
        "confidence_level": confidence_level,
        "confidence_score": round(confidence_score, 2),
        "information_type": information_type.value,
        "sources_used": sources_used,
        "assumptions": assumptions,
        "minimum_info_needed": minimum_info_needed,
        "farmer_message": farmer_message,
        "provisional": provisional,
    }


def _latest_observation(
    db: Optional[Session],
    field_id: Optional[int],
    obs_types: Tuple[str, ...],
    max_age_days: int = 30,
) -> Optional[models.FarmerObservationModel]:
    if db is None or not field_id:
        return None
    cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=max_age_days)
    return (
        db.query(models.FarmerObservationModel)
        .filter(
            models.FarmerObservationModel.field_id == field_id,
            models.FarmerObservationModel.observation_type.in_(obs_types),
            models.FarmerObservationModel.recorded_at >= cutoff,
        )
        .order_by(models.FarmerObservationModel.recorded_at.desc())
        .first()
    )


class UnifiedIntelligenceService:
    """Centralized fallback hierarchy & advisory synthesis service."""

    @classmethod
    def resolve_soil_moisture(
        cls,
        field: models.FieldModel,
        db: Optional[Session] = None,
        weather_forecast: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        SOIL MOISTURE Fallback Hierarchy:
        1. Field sensor measurement (FarmerObservationModel: soil_sensor)
        2. Recent verified soil observation (FarmerObservationModel: soil_moisture or DB SoilMoistureModel <=7d)
        3. Weather and rainfall water-balance model (Open-Meteo rootzone + FAO-56 soil AWC)
        4. Satellite-supported moisture indicator (NDMI — explicitly disclosed as canopy water proxy, NOT root-zone probe)
        5. Soil-type & crop-stage heuristic estimation (last resort — zero dead end)
        """
        soil_type = getattr(field, "soil_type", None) or "Loam"
        crop_type = getattr(field, "crop_type", None) or "Paddy (Rice)"
        soil_props = IrrigationEngine.get_soil_properties(soil_type)

        # Tier 1: Connected / Logged Field Sensor Measurement
        sensor_obs = _latest_observation(db, field.id, ("soil_sensor",), max_age_days=3)
        if sensor_obs and sensor_obs.observed_value is not None:
            pct = max(0.0, min(100.0, float(sensor_obs.observed_value)))
            return build_variable_assessment(
                variable="soil_moisture",
                value=round(pct, 1),
                display_value=f"{pct:.1f}%",
                unit="% available water",
                information_type=InformationType.MEASURED,
                source=sensor_obs.source_label or "In-Situ Field Soil Moisture Sensor",
                timestamp=sensor_obs.recorded_at.isoformat() if sensor_obs.recorded_at else None,
                estimation_method="Direct root-zone sensor reading logged for this parcel.",
                confidence_level="HIGH",
                confidence_score=0.92,
                fallback_level=1,
                assumptions=[f"Sensor depth aligned to {crop_type} active root zone."],
                caveats=["Sensor calibration drifts seasonally; cross-check visually after heavy rain."],
                farmer_message=f"Direct sensor reading shows {pct:.0f}% available moisture in {soil_type} soil.",
                minimum_info_needed=[],
            )

        # Tier 2A: Recent Farmer Manual Field Observation
        user_obs = _latest_observation(db, field.id, ("soil_moisture",), max_age_days=7)
        if user_obs and user_obs.observed_value is not None:
            pct = max(0.0, min(100.0, float(user_obs.observed_value)))
            return build_variable_assessment(
                variable="soil_moisture",
                value=round(pct, 1),
                display_value=f"{pct:.1f}%",
                unit="% available water",
                information_type=InformationType.USER_REPORTED,
                source=user_obs.source_label or "Farmer Manual Feel / Tensiometer Observation",
                timestamp=user_obs.recorded_at.isoformat() if user_obs.recorded_at else None,
                estimation_method="Farmer-reported topsoil/root-zone check.",
                confidence_level="MODERATE",
                confidence_score=0.78,
                fallback_level=2,
                assumptions=[f"Field check reflects representative moisture for {field.name}."],
                caveats=["Field feel checks may underestimate subsoil dryness below 15 cm."],
                farmer_message=(
                    f"Using your recent field check ({pct:.0f}% available moisture). "
                    "Add an automated probe reading for higher precision."
                ),
                minimum_info_needed=["Automated soil probe reading if available"],
            )

        # Tier 3: Weather + Rainfall Soil Water Balance (Open-Meteo Root-Zone + FAO-56 Soil AWC)
        fc = weather_forecast
        if fc is None:
            try:
                fc = OpenMeteoAdapter.get_forecast(field.latitude, field.longitude)
            except Exception:
                fc = None

        rootzone_sm = fc.get("soil_moisture_rootzone") if isinstance(fc, dict) else None
        if rootzone_sm is not None:
            theta_fc = soil_props["theta_fc"]
            theta_wp = soil_props["theta_wp"]
            if rootzone_sm >= theta_fc:
                pct = 100.0
            elif rootzone_sm <= theta_wp:
                pct = 0.0
            else:
                pct = round(((rootzone_sm - theta_wp) / (theta_fc - theta_wp)) * 100.0, 1)

            is_cached_fc = bool(fc.get("is_cached"))
            conf_lvl, conf_score = _cap_confidence(
                "MODERATE" if not is_cached_fc else "LOW",
                0.70 if not is_cached_fc else 0.55,
                "MODERATE",
                0.75,
            )
            return build_variable_assessment(
                variable="soil_moisture",
                value=pct,
                display_value=f"{pct:.1f}%",
                unit="% available water",
                information_type=InformationType.MODEL_ESTIMATED,
                source="Open-Meteo NWP Root-Zone Water Balance (FAO-56 AWC)",
                timestamp=fc.get("observed_at") if isinstance(fc, dict) else None,
                estimation_method=(
                    f"Converted modeled volumetric water ({rootzone_sm:.3f} m3/m3) using "
                    f"{soil_type} thresholds (FC={theta_fc}, WP={theta_wp})."
                ),
                confidence_level=conf_lvl,
                confidence_score=conf_score,
                fallback_level=3,
                assumptions=[
                    f"Assumes soil texture is {soil_type}.",
                    "Regional weather grid (9–11 km) approximates parcel rainfall unless local gauge differs.",
                ],
                caveats=["Not a physical soil sensor reading; check topsoil with a trowel before pumping."],
                farmer_message=(
                    f"Your field sensor is not connected. GeoPulse estimated {pct:.0f}% soil-water availability "
                    f"using recent weather, rainfall, and {soil_type} soil properties."
                ),
                minimum_info_needed=[
                    "Log a quick topsoil feel check (Dry / Moist / Wet) in Observations",
                    "Verify soil texture in Field Settings",
                ],
            )

        # Tier 2B: Recent Verified Database Moisture Record (non-stale fallback if Open-Meteo unreachable)
        if db is not None and field.id:
            db_sm = (
                db.query(models.SoilMoistureModel)
                .filter(models.SoilMoistureModel.field_id == field.id)
                .order_by(models.SoilMoistureModel.recorded_at.desc())
                .first()
            )
            if db_sm is not None:
                age_h = _age_hours(db_sm.recorded_at)
                if age_h is None or age_h <= 24 * 7:
                    pct = float(db_sm.moisture_percentage)
                    return build_variable_assessment(
                        variable="soil_moisture",
                        value=round(pct, 1),
                        display_value=f"{pct:.1f}%",
                        unit="% available water",
                        information_type=InformationType.HISTORICAL,
                        source=db_sm.data_source or "Recent Parcel Moisture Record",
                        timestamp=db_sm.recorded_at,
                        estimation_method="Carried forward verified observation within 7-day validity window.",
                        confidence_level="LOW",
                        confidence_score=0.52,
                        fallback_level=2,
                        assumptions=[f"Field moisture drift since {db_sm.recorded_at[:10]} assumed mild."],
                        caveats=["Weather feed was unreachable; prior observation may be slightly drier today."],
                        farmer_message=(
                            f"Live weather soil-water feed is unavailable. Showing your latest verified moisture "
                            f"record ({pct:.0f}%); inspect topsoil before starting pumps."
                        ),
                        minimum_info_needed=["Manual soil moisture observation", "Live weather sync"],
                    )

        # Tier 4: Satellite-Supported Moisture Indicator (NDMI canopy wetness proxy — NEVER called root-zone probe)
        if db is not None and field.id:
            sat = (
                db.query(models.SatelliteRecordModel)
                .filter(
                    models.SatelliteRecordModel.field_id == field.id,
                    models.SatelliteRecordModel.is_sample == False,  # noqa: E712
                )
                .order_by(models.SatelliteRecordModel.id.desc())
                .first()
            )
            if sat is not None and sat.ndwi_value is not None:
                ndmi = float(sat.ndwi_value)
                proxy_pct = round(max(15.0, min(90.0, ((ndmi + 0.3) / 0.8) * 100.0)), 1)
                return build_variable_assessment(
                    variable="soil_moisture",
                    value=proxy_pct,
                    display_value=f"~{proxy_pct:.0f}% (Canopy Proxy)",
                    unit="% estimated index",
                    information_type=InformationType.AI_INFERRED,
                    source=f"Sentinel-2 Canopy NDMI Proxy ({sat.recorded_date})",
                    timestamp=sat.recorded_date,
                    estimation_method=f"Mapped canopy water index NDMI ({ndmi:.2f}) to approximate hydration tier.",
                    confidence_level="LOW",
                    confidence_score=0.40,
                    fallback_level=4,
                    assumptions=[
                        "NDMI observes leaf water status, NOT direct root-zone soil moisture.",
                        "Canopy cover assumed adequate to reflect moisture status.",
                    ],
                    caveats=[
                        "Do not treat NDMI as a soil probe measurement; clouds or young seedlings weaken correlation."
                    ],
                    farmer_message=(
                        f"Soil probe and weather model are offline. Recent satellite leaf hydration (NDMI {ndmi:.2f}) "
                        "suggests moderate moisture—check root-zone soil 10 cm deep before irrigating."
                    ),
                    minimum_info_needed=["Farmer topsoil check", "Soil texture & last irrigation date"],
                )

        # Tier 5: Soil-Type & Crop-Stage Baseline Estimation (Guaranteed Zero Dead-End)
        stage_pct_map = {"paddy": 68.0, "rice": 68.0, "cotton": 52.0, "wheat": 56.0, "corn": 55.0}
        base_pct = stage_pct_map.get(_crop_key(crop_type), 55.0)
        if "sand" in soil_type.lower():
            base_pct = max(38.0, base_pct - 10.0)
        elif "clay" in soil_type.lower() or "black" in soil_type.lower():
            base_pct = min(75.0, base_pct + 6.0)
        return build_variable_assessment(
            variable="soil_moisture",
            value=round(base_pct, 1),
            display_value=f"~{base_pct:.0f}% (Provisional Baseline)",
            unit="% estimated",
            information_type=InformationType.MODEL_ESTIMATED,
            source=f"Regional Soil-Crop Heuristic ({soil_type} / {crop_type})",
            timestamp=_now_utc_iso(),
            estimation_method="Baseline water-holding heuristic from soil texture and crop physiology.",
            confidence_level="VERY_LOW",
            confidence_score=0.28,
            fallback_level=5,
            assumptions=[
                f"No sensor, weather water-balance, or clear satellite observation available.",
                f"Assumes typical {soil_type} drainage under {crop_type}.",
            ],
            caveats=["Low-confidence heuristic only. Always inspect topsoil before pump scheduling."],
            farmer_message=(
                f"Your field sensor and weather soil model are offline. Based on your {soil_type} soil and "
                f"{crop_type}, GeoPulse provides a provisional check only — log a quick soil observation to improve accuracy."
            ),
            minimum_info_needed=[
                "Manual soil feel observation (Dry / Damp / Wet)",
                "Last irrigation or rainfall date",
            ],
        )

    @classmethod
    def resolve_weather(
        cls,
        lat: float,
        lon: float,
        field: Optional[models.FieldModel] = None,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """
        WEATHER Fallback Hierarchy:
        1. Live Open-Meteo NWP forecast
        2. Secondary provider (NASA POWER agroclimatology / adapter cache)
        3. Recent DB cached forecast or farmer weather observation
        4. Regional monthly historical climatology context
        """
        raw_om: Dict[str, Any] = {}
        try:
            raw_om = OpenMeteoAdapter.get_forecast(lat, lon)
        except Exception as exc:
            logger.warning("[UnifiedAI] OpenMeteoAdapter failed cleanly: %s", type(exc).__name__)

        status_val = raw_om.get("status")
        has_core = all(
            raw_om.get(k) is not None
            for k in ("temperature_c", "humidity_percent", "precipitation_mm", "wind_speed_kmh")
        )
        if status_val in ("LIVE_SUCCESS", "CACHED_PREVIOUS_OBSERVATION") and has_core:
            is_cached = bool(raw_om.get("is_cached")) or status_val != "LIVE_SUCCESS"
            info_type = InformationType.HISTORICAL if is_cached else InformationType.PROVIDER_FORECAST
            conf_lvl, conf_score = ("MODERATE", 0.72) if is_cached else ("HIGH", 0.88)
            msg = (
                "Live weather temporarily fell back to a recent verified NWP cache."
                if is_cached
                else "Live Open-Meteo NWP forecast active for your field coordinates."
            )
            payload = dict(raw_om)
            payload.update(
                build_variable_assessment(
                    variable="weather",
                    value=raw_om["temperature_c"],
                    display_value=f"{raw_om['temperature_c']:.1f}°C",
                    unit="°C",
                    information_type=info_type,
                    source=raw_om.get("attribution") or "Open-Meteo NWP",
                    timestamp=raw_om.get("observed_at"),
                    estimation_method="Open-Meteo High-Resolution NWP Grid",
                    confidence_level=conf_lvl,
                    confidence_score=conf_score,
                    fallback_level=3 if is_cached else 1,
                    assumptions=["Grid resolution ~9–11 km; local squalls may differ."],
                    caveats=["NWP forecast model, not an in-field weather station."],
                    farmer_message=msg,
                    minimum_info_needed=[],
                )
            )
            return payload

        # Tier 2: Secondary Provider (NASA POWER LaRC Agroclimatology)
        nasa = NasaPowerAdapter.get_agroclimatology(lat, lon)
        nasa_live = nasa.get("status") == "LIVE_SUCCESS"

        # Tier 3A: Farmer-Reported Weather Observation
        if field is not None and db is not None:
            w_obs = _latest_observation(db, field.id, ("weather",), max_age_days=2)
            obs_payload = _parse_payload(w_obs)
            if w_obs and (w_obs.observed_value is not None or obs_payload):
                temp_c = float(obs_payload.get("temperature_c") or w_obs.observed_value or 29.0)
                humidity = float(obs_payload.get("humidity_percent") or 68.0)
                precip = float(obs_payload.get("precipitation_mm") or 0.0)
                wind = float(obs_payload.get("wind_speed_kmh") or 9.0)
                return {
                    **build_variable_assessment(
                        variable="weather",
                        value=temp_c,
                        display_value=f"{temp_c:.1f}°C (Farmer Report)",
                        unit="°C",
                        information_type=InformationType.USER_REPORTED,
                        source=w_obs.source_label or "Farmer Local Weather Observation",
                        timestamp=w_obs.recorded_at.isoformat() if w_obs.recorded_at else None,
                        estimation_method="Field-reported temperature/rain condition paired with NASA POWER context.",
                        confidence_level="MODERATE",
                        confidence_score=0.68,
                        fallback_level=3,
                        assumptions=["Local field weather reported within the past 48 hours."],
                        caveats=["Wind speed & ET0 fallback estimates remain approximate without NWP."],
                        farmer_message="Live NWP is unreachable. Using your recent field weather report for advisory safety.",
                        minimum_info_needed=[],
                    ),
                    "temperature_c": temp_c,
                    "humidity_percent": humidity,
                    "precipitation_mm": precip,
                    "rain_next_24h_mm": precip,
                    "rain_next_48h_mm": precip,
                    "precipitation_probability_pct": 60.0 if precip > 0 else 15.0,
                    "wind_speed_kmh": wind,
                    "wind_gusts_kmh": wind,
                    "et0_fao_evapotranspiration_mm": 4.2,
                    "is_live": False,
                    "is_cached": False,
                    "condition_text": w_obs.observed_text or "Farmer Reported Conditions",
                    "condition_text_ta": "விவசாயி பதிவு செய்த வானிலை",
                    "data_freshness_label": "Farmer Observation",
                }

        # Tier 3B: Recent DB WeatherModel Row
        if db is not None:
            db_w = db.query(models.WeatherModel).order_by(models.WeatherModel.updated_at.desc()).first()
            if db_w is not None:
                age_h = _age_hours(db_w.updated_at)
                if age_h is None or age_h <= 48.0:
                    return {
                        **build_variable_assessment(
                            variable="weather",
                            value=db_w.temperature_c,
                            display_value=f"{db_w.temperature_c:.1f}°C (Cached)",
                            unit="°C",
                            information_type=InformationType.HISTORICAL,
                            source=f"{db_w.data_source} (Cached)" + (" + NASA POWER" if nasa_live else ""),
                            timestamp=db_w.updated_at.isoformat() if db_w.updated_at else None,
                            estimation_method="Most recent persisted forecast cache within 48h window.",
                            confidence_level="LOW",
                            confidence_score=0.48,
                            fallback_level=3,
                            assumptions=["Conditions assumed stable since last cached forecast."],
                            caveats=["Do not spray herbicides/pesticides if field wind feels gusty right now."],
                            farmer_message=(
                                "Live weather API is unreachable. Showing your recent cached forecast and solar context; "
                                "check field wind visually before spraying."
                            ),
                            minimum_info_needed=["Manual weather observation", "Restore internet sync"],
                        ),
                        "temperature_c": float(db_w.temperature_c),
                        "humidity_percent": float(db_w.humidity_percent),
                        "precipitation_mm": float(db_w.precipitation_mm),
                        "rain_next_24h_mm": float(db_w.precipitation_mm),
                        "rain_next_48h_mm": float(db_w.precipitation_mm),
                        "precipitation_probability_pct": 15.0,
                        "wind_speed_kmh": float(db_w.wind_speed_kmh),
                        "wind_gusts_kmh": float(db_w.wind_speed_kmh),
                        "et0_fao_evapotranspiration_mm": 4.2,
                        "is_live": False,
                        "is_cached": True,
                        "condition_text": "Cached Weather Reference",
                        "condition_text_ta": "சேமிக்கப்பட்ட வானிலை குறிப்பு",
                        "data_freshness_label": "Cached Forecast",
                    }

        # Tier 4: Historical Monthly Climatology + Secondary Solar Irradiance Context
        month = datetime.now(IST_TIMEZONE).month
        clim = _REGIONAL_CLIMATOLOGY_BY_MONTH.get(month, _REGIONAL_CLIMATOLOGY_BY_MONTH[11])
        src = (
            f"NASA POWER Solar ({nasa.get('solar_radiation_mj_m2')} MJ/m2) + Regional Monthly Climatology"
            if nasa_live
            else "Regional Monthly Historical Climatology Baseline"
        )
        tier = 2 if nasa_live else 4
        return {
            **build_variable_assessment(
                variable="weather",
                value=clim["temp_c"],
                display_value=f"~{clim['temp_c']:.1f}°C (Seasonal Norm)",
                unit="°C",
                information_type=InformationType.HISTORICAL,
                source=src,
                timestamp=_now_utc_iso(),
                estimation_method="Seasonal monthly climatological normal combined with NASA POWER solar irradiance where available.",
                confidence_level="LOW" if nasa_live else "VERY_LOW",
                confidence_score=0.45 if nasa_live else 0.30,
                fallback_level=tier,
                assumptions=[f"Uses month-{month:02d} regional normal for Tamil Nadu / South India."],
                caveats=["Climatology cannot predict today's sudden rain or wind squalls."],
                farmer_message=(
                    "Live weather providers are temporarily offline. Showing seasonal climate context; "
                    "confirm local wind and sky visually before any chemical spraying."
                ),
                minimum_info_needed=["Log today's field weather (Rain/Wind)", "Retry when network resumes"],
            ),
            "temperature_c": clim["temp_c"],
            "humidity_percent": clim["humidity_pct"],
            "precipitation_mm": clim["precip_mm"],
            "rain_next_24h_mm": clim["precip_mm"],
            "rain_next_48h_mm": round(clim["precip_mm"] * 1.5, 1),
            "precipitation_probability_pct": 25.0,
            "wind_speed_kmh": clim["wind_kmh"],
            "wind_gusts_kmh": round(clim["wind_kmh"] * 1.35, 1),
            "et0_fao_evapotranspiration_mm": clim["et0_mm"],
            "is_live": False,
            "is_cached": False,
            "condition_text": "Seasonal Climatology Context",
            "condition_text_ta": "பருவகால வானிலை மதிப்பீடு",
            "data_freshness_label": "Seasonal Historical Context",
        }

    @classmethod
    def resolve_fertilizer(
        cls,
        *,
        crop_type: str,
        area_acres: float,
        vigor_status: str = "Moderate",
        soil_dryness: str = "Normal",
        soil_texture: str = "loam",
        field: Optional[models.FieldModel] = None,
        db: Optional[Session] = None,
        soil_test_n_kg_ha: Optional[float] = None,
        soil_test_p_kg_ha: Optional[float] = None,
        soil_test_k_kg_ha: Optional[float] = None,
        growth_stage: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        FERTILIZER Fallback Hierarchy:
        1. Soil-test-based recommendation (lab Soil Health Card / logged NPK)
        2. Crop nutrient budget + known field history (logged fertilizer expenses + vigor + growth stage)
        3. Regional ICAR / TNAU crop recommendations
        4. Safe provisional recommendation when critical inputs (area/crop/soil-test) are missing
        """
        field_id = field.id if field else None
        effective_crop = crop_type or (field.crop_type if field else "")
        effective_area = area_acres if area_acres and area_acres > 0 else (field.area_acres if field and field.area_acres else 0.0)
        effective_texture = soil_texture or (field.soil_type if field and field.soil_type else "loam")

        if field is not None and db is not None:
            allowed, gate = LandValidationService.ensure_field_validated_for_analysis(field, db)
            if not allowed and gate is not None:
                rec = build_recommendation(
                    domain="fertilizer",
                    action="Verify cultivated agricultural land before computing fertilizer doses.",
                    reason=gate["farmer_message"],
                    timing="After parcel validation succeeds",
                    estimated_quantity=None,
                    expected_benefit="Prevents purchasing or spreading fertilizer on unverified or built-up property.",
                    risks_and_conditions="Fertilizer quantities remain paused while parcel status is non-agricultural or unverified.",
                    confidence_level="LOW",
                    confidence_score=0.10,
                    information_type=InformationType.UNKNOWN,
                    sources_used=["GeoPulse Land Suitability Gate"],
                    assumptions=[],
                    minimum_info_needed=["Valid agricultural field boundary"],
                    farmer_message=gate["farmer_message"],
                    provisional=True,
                )
                return {
                    "crop_type": effective_crop or "Unspecified",
                    "area_acres": 0.0,
                    "soil_texture": effective_texture.title(),
                    "urea_total_kg": 0.0,
                    "dap_total_kg": 0.0,
                    "mop_total_kg": 0.0,
                    "urea_per_acre_kg": 0.0,
                    "dap_per_acre_kg": 0.0,
                    "mop_per_acre_kg": 0.0,
                    "elemental_nutrients_kg": {"nitrogen_n": 0.0, "phosphorus_p2o5": 0.0, "potassium_k2o": 0.0},
                    "schedule": [],
                    "safety_tips": [gate["farmer_message"]],
                    "suitability_blocked": True,
                    "land_validation_status": gate["land_validation_status"],
                    "information_type": InformationType.UNKNOWN.value,
                    "confidence": "Restricted (Unverified / Non-Agricultural Parcel)",
                    "confidence_score": 0.10,
                    "fallback_level": 4,
                    "farmer_message": gate["farmer_message"],
                    "assumptions": [],
                    "minimum_info_needed": rec["minimum_info_needed"],
                    "recommendation": rec,
                }

        # Critical input guard: never emit unsafe bulk chemical quantities for invalid/missing area
        if effective_area <= 0 or not effective_crop.strip() or effective_crop.strip().lower() in ("unspecified", "unknown"):
            rec = build_recommendation(
                domain="fertilizer",
                action="Measure parcel area and obtain a Soil Health Card test before buying bulk fertilizer.",
                reason="Chemical N-P-K dosages scale directly with field acreage and soil nutrient status.",
                timing="Before basal or top-dressing application",
                estimated_quantity=None,
                expected_benefit="Prevents root scorch, nitrogen leaching, and wasted fertilizer spend.",
                risks_and_conditions="Applying uncalibrated broadcast Urea can burn roots or cause crop lodging.",
                confidence_level="LOW",
                confidence_score=0.30,
                information_type=InformationType.MODEL_ESTIMATED,
                sources_used=["ICAR / TNAU Safe Provisional Nutrient Guard"],
                assumptions=["Field area or crop name missing/zero."],
                minimum_info_needed=["Field area (acres)", "Crop type", "Optional Soil Health Card N-P-K"],
                farmer_message=(
                    "Provisional guidance only: enter your field area and crop to calculate safe split fertilizer quantities."
                ),
                provisional=True,
            )
            return {
                "crop_type": effective_crop or "Unspecified",
                "area_acres": 0.0,
                "soil_texture": effective_texture.title(),
                "urea_total_kg": 0.0,
                "dap_total_kg": 0.0,
                "mop_total_kg": 0.0,
                "urea_per_acre_kg": 0.0,
                "dap_per_acre_kg": 0.0,
                "mop_per_acre_kg": 0.0,
                "elemental_nutrients_kg": {"nitrogen_n": 0.0, "phosphorus_p2o5": 0.0, "potassium_k2o": 0.0},
                "schedule": [],
                "safety_tips": [rec["action"], rec["risks_and_conditions"]],
                "information_type": InformationType.MODEL_ESTIMATED.value,
                "confidence": "Low (Provisional)",
                "confidence_score": 0.30,
                "fallback_level": 4,
                "farmer_message": rec["farmer_message"],
                "assumptions": rec["assumptions"],
                "minimum_info_needed": rec["minimum_info_needed"],
                "recommendation": rec,
            }

        base = calculate_fertilizer_dosage(
            crop_type=effective_crop,
            area_acres=effective_area,
            vigor_status=vigor_status or "Moderate",
            soil_dryness=soil_dryness or "Normal",
            soil_texture=effective_texture,
        )

        # Tier 1: Direct or Stored Lab Soil-Test NPK Adjustment
        soil_obs = _latest_observation(db, field_id, ("soil_test_npk",), max_age_days=180)
        obs_npk = _parse_payload(soil_obs)
        n_val = soil_test_n_kg_ha if soil_test_n_kg_ha is not None else obs_npk.get("n_kg_ha")
        p_val = soil_test_p_kg_ha if soil_test_p_kg_ha is not None else obs_npk.get("p_kg_ha")
        k_val = soil_test_k_kg_ha if soil_test_k_kg_ha is not None else obs_npk.get("k_kg_ha")

        if any(v is not None for v in (n_val, p_val, k_val)):
            # ICAR STCR standard tier adjustments: high soil nutrient -> reduce 25%, low -> +15%
            n_mult = 0.75 if (n_val is not None and float(n_val) >= 450) else (1.15 if (n_val is not None and float(n_val) < 280) else 1.0)
            p_mult = 0.75 if (p_val is not None and float(p_val) >= 22) else (1.15 if (p_val is not None and float(p_val) < 11) else 1.0)
            k_mult = 0.75 if (k_val is not None and float(k_val) >= 280) else (1.15 if (k_val is not None and float(k_val) < 120) else 1.0)
            base["urea_per_acre_kg"] = round(base["urea_per_acre_kg"] * n_mult, 1)
            base["dap_per_acre_kg"] = round(base["dap_per_acre_kg"] * p_mult, 1)
            base["mop_per_acre_kg"] = round(base["mop_per_acre_kg"] * k_mult, 1)
            base["urea_total_kg"] = round(base["urea_per_acre_kg"] * effective_area, 1)
            base["dap_total_kg"] = round(base["dap_per_acre_kg"] * effective_area, 1)
            base["mop_total_kg"] = round(base["mop_per_acre_kg"] * effective_area, 1)
            base["elemental_nutrients_kg"] = {
                "nitrogen_n": round(base["urea_total_kg"] * 0.46 + base["dap_total_kg"] * 0.18, 1),
                "phosphorus_p2o5": round(base["dap_total_kg"] * 0.46, 1),
                "potassium_k2o": round(base["mop_total_kg"] * 0.60, 1),
            }
            rec = build_recommendation(
                domain="fertilizer",
                action=f"Apply split dosages adjusted to Soil Health Card: {base['urea_total_kg']} kg Urea, {base['dap_total_kg']} kg DAP, {base['mop_total_kg']} kg MOP.",
                reason=f"Lab Soil-Test N-P-K ({n_val}/{p_val}/{k_val} kg/ha) calibrated against ICAR/TNAU {effective_crop} target.",
                timing=growth_stage or "Follow split schedule when topsoil is moist (<=45 kg urea/acre/pass)",
                estimated_quantity=f"Urea {base['urea_total_kg']} kg, DAP {base['dap_total_kg']} kg, MOP {base['mop_total_kg']} kg",
                expected_benefit="Balances nutrient uptake while reducing fertilizer waste and groundwater runoff.",
                risks_and_conditions="Never top-dress onto dry cracked soil or immediately before heavy storm runoff.",
                confidence_level="HIGH",
                confidence_score=0.88,
                information_type=InformationType.MEASURED,
                sources_used=["Lab Soil Health Card / Observation", "ICAR-TNAU Split Dosage Calculator"],
                assumptions=[f"Applied over {effective_area:.1f} acres on {effective_texture} soil."],
                minimum_info_needed=[],
                farmer_message=(
                    f"Using your Soil Health Card N-P-K test ({n_val or '-'} / {p_val or '-'} / {k_val or '-'} kg/ha) "
                    f"to tailor {effective_crop} nutrition."
                ),
            )
            base.update({
                "information_type": InformationType.MEASURED.value,
                "confidence": "High (Soil-Test Calibrated)",
                "confidence_score": 0.88,
                "fallback_level": 1,
                "farmer_message": rec["farmer_message"],
                "assumptions": rec["assumptions"],
                "minimum_info_needed": [],
                "recommendation": rec,
            })
            return base

        # Tier 2: Field History (Logged Fertilizer Expenses + Satellite Vigor)
        fert_expenses = []
        if db is not None and field_id:
            fert_expenses = (
                db.query(models.FarmExpenseModel)
                .filter(
                    models.FarmExpenseModel.field_id == field_id,
                    models.FarmExpenseModel.category.ilike("%fert%"),
                )
                .all()
            )
        has_history = bool(fert_expenses) or vigor_status.lower() not in ("", "unknown")
        tier = 2 if fert_expenses else 3
        conf_lvl, conf_score = ("MODERATE", 0.68) if fert_expenses else ("MODERATE", 0.60)
        assumptions = [
            f"No lab Soil Health Card uploaded; using regional ICAR/TNAU N-P-K guideline for {effective_crop}.",
            f"Satellite/canopy vigor assumed '{vigor_status}'. Optical NDVI cannot measure soil P/K.",
        ]
        if fert_expenses:
            assumptions.append(f"Found {len(fert_expenses)} logged fertilizer expense entry(ies) in parcel budget.")

        msg = (
            f"No soil-test lab report is linked to this field. Showing ICAR/TNAU split nutrition for {effective_crop} "
            f"on {effective_texture} soil — verify with a Soil Health Card for exact savings."
        )
        rec = build_recommendation(
            domain="fertilizer",
            action=f"Follow provisional split schedule: {base['urea_total_kg']} kg Urea, {base['dap_total_kg']} kg DAP, {base['mop_total_kg']} kg MOP (max 45 kg urea/acre/pass).",
            reason=f"Derived from ICAR/TNAU crop budget adjusted for {effective_texture} leaching risk and {vigor_status} canopy vigor.",
            timing=growth_stage or "Split across Basal, Tillering/Vegetative, and Pre-Flowering stages when soil is moist.",
            estimated_quantity=f"Urea {base['urea_total_kg']} kg, DAP {base['dap_total_kg']} kg, MOP {base['mop_total_kg']} kg",
            expected_benefit="Supports balanced vegetative-to-reproductive nutrition while capping single-pass burn risk.",
            risks_and_conditions="Do not apply if heavy rain (>=10 mm/24h) is expected or root zone is bone dry.",
            confidence_level=conf_lvl,
            confidence_score=conf_score,
            information_type=InformationType.MODEL_ESTIMATED if has_history else InformationType.HISTORICAL,
            sources_used=["ICAR / TNAU Agritech Nutrient Budget", "GeoPulse Soil Texture & Vigor Adjustment"],
            assumptions=assumptions,
            minimum_info_needed=["Soil Health Card N-P-K lab values", "Recent fertilizer dose already applied"],
            farmer_message=msg,
            provisional=True,
        )
        base.update({
            "information_type": rec["information_type"],
            "confidence": f"Moderate ({int(conf_score * 100)}%, No Soil Test)",
            "confidence_score": conf_score,
            "fallback_level": tier,
            "farmer_message": msg,
            "assumptions": assumptions,
            "minimum_info_needed": rec["minimum_info_needed"],
            "recommendation": rec,
        })
        return base

    @classmethod
    def resolve_market(
        cls,
        *,
        commodity: Optional[str] = None,
        district: Optional[str] = None,
        state: Optional[str] = None,
        field: Optional[models.FieldModel] = None,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """
        MARKET Fallback Hierarchy (never returns a dead end, never calls benchmarks live):
        1. Live official AGMARKNET / data.gov.in feed
        2. Latest verified mandi DB observation or farmer-reported local mandi price
        3. Historical market trend across recent observations
        4. Estimated comparable regional crop price range
        """
        target_crop = commodity or (field.crop_type if field else "Paddy")
        crop_k = _crop_key(target_crop)

        adapter = AgmarknetAdapter()
        live_prices = adapter.get_mandi_prices(commodity=target_crop, district=district, state=state)
        if live_prices:
            top = live_prices[0]
            return {
                "commodity": top["commodity"],
                "records": live_prices,
                "modal_price_per_quintal": top["modal_price_per_quintal"],
                "min_price": top["min_price"],
                "max_price": top["max_price"],
                "trend_summary": "Live APMC arrival price",
                "information_type": InformationType.OBSERVED.value,
                "confidence_level": "HIGH",
                "confidence_score": 0.90,
                "fallback_level": 1,
                "source": top["provenance"],
                "timestamp": top["arrival_date"],
                "farmer_message": (
                    f"Live APMC quote at {top['market']} ({top['district']}): "
                    f"Rs {top['modal_price_per_quintal']:.0f}/quintal."
                ),
                "minimum_info_needed": [],
            }

        # Tier 2A: Farmer-reported local mandi quote
        field_id = field.id if field else None
        m_obs = _latest_observation(db, field_id, ("market_price",), max_age_days=14)
        if m_obs and m_obs.observed_value is not None:
            p = float(m_obs.observed_value)
            return {
                "commodity": target_crop,
                "records": [],
                "modal_price_per_quintal": p,
                "min_price": round(p * 0.94, 1),
                "max_price": round(p * 1.06, 1),
                "trend_summary": "Recent farmer-reported mandi rate",
                "information_type": InformationType.USER_REPORTED.value,
                "confidence_level": "MODERATE",
                "confidence_score": 0.65,
                "fallback_level": 2,
                "source": m_obs.source_label or "Farmer Local Mandi Report",
                "timestamp": m_obs.recorded_at.isoformat() if m_obs.recorded_at else None,
                "farmer_message": (
                    f"Live AGMARKNET feed is unavailable. Using your recent local mandi report "
                    f"(Rs {p:.0f}/quintal)."
                ),
                "minimum_info_needed": ["DATA_GOV_IN_API_KEY for live APMC arrivals"],
            }

        # Tier 2B / 3: Latest DB MandiPriceModel rows + historical trend
        if db is not None:
            query = db.query(models.MandiPriceModel)
            search_term = "Paddy" if crop_k in ("paddy", "rice") else ("Corn" if crop_k == "corn" else target_crop.split("(")[0].strip())
            rows = query.filter(models.MandiPriceModel.commodity.ilike(f"%{search_term}%")).all()
            if not rows:
                rows = query.all()
            if rows:
                matched = [r for r in rows if search_term.lower() in r.commodity.lower()]
                exact_match = bool(matched)
                chosen = matched if exact_match else rows
                modals = [r.modal_price for r in chosen]
                trends = [r.trend_pct for r in chosen]
                avg_modal = round(sum(modals) / len(modals), 1)
                avg_trend = round(sum(trends) / len(trends), 2)
                min_p = round(min(r.min_price for r in chosen), 1)
                max_p = round(max(r.max_price for r in chosen), 1)
                latest_date = max(r.recorded_date for r in chosen)
                if exact_match:
                    info_type = InformationType.HISTORICAL
                    tier = 2
                    conf_lvl, conf_score = "MODERATE", 0.58
                    msg = (
                        f"Today's live market price is unavailable. Here is the latest verified reference for "
                        f"{chosen[0].commodity}: Rs {avg_modal:.0f}/quintal (recorded {latest_date}, trend {avg_trend:+.1f}%)."
                    )
                else:
                    info_type = InformationType.MODEL_ESTIMATED
                    tier = 4
                    conf_lvl, conf_score = "LOW", 0.35
                    msg = (
                        f"Live and crop-specific mandi rows for {target_crop} are unavailable; showing comparable APMC market spread "
                        f"(Rs {min_p:.0f}–Rs {max_p:.0f}/quintal) as reference context only."
                    )
                return {
                    "commodity": target_crop,
                    "records": [
                        {
                            "mandi_name": r.mandi_name,
                            "state": r.state,
                            "commodity": r.commodity,
                            "min_price": r.min_price,
                            "max_price": r.max_price,
                            "modal_price": r.modal_price,
                            "trend_pct": r.trend_pct,
                            "recorded_date": r.recorded_date,
                        }
                        for r in chosen[:5]
                    ],
                    "modal_price_per_quintal": avg_modal,
                    "min_price": min_p,
                    "max_price": max_p,
                    "trend_summary": f"Historical trend: {avg_trend:+.1f}%",
                    "information_type": info_type.value,
                    "confidence_level": conf_lvl,
                    "confidence_score": conf_score,
                    "fallback_level": tier,
                    "source": "GeoPulse Historical APMC Bulletin Reference",
                    "timestamp": latest_date,
                    "farmer_message": msg,
                    "minimum_info_needed": [
                        "Call nearby APMC yard for today's moisture-adjusted bid",
                        "Configure DATA_GOV_IN_API_KEY for live daily arrivals",
                    ],
                }

        # Tier 4: Comparable Regional Commodity Price Band (Guaranteed Zero Dead-End)
        band = _COMPARABLE_MARKET_BANDS.get(crop_k, _COMPARABLE_MARKET_BANDS["paddy"])
        return {
            "commodity": target_crop,
            "records": [],
            "modal_price_per_quintal": band["modal"],
            "min_price": band["min"],
            "max_price": band["max"],
            "trend_summary": f"Estimated regional range ({band['note']})",
            "information_type": InformationType.MODEL_ESTIMATED.value,
            "confidence_level": "LOW",
            "confidence_score": 0.35,
            "fallback_level": 4,
            "source": "Comparable MSP / Regional Market Reference Band",
            "timestamp": _now_utc_iso(),
            "farmer_message": (
                f"Today's live market price is unavailable. Comparable regional {target_crop} range is "
                f"Rs {band['min']:.0f}–Rs {band['max']:.0f}/quintal ({band['note']}); verify moisture/grade deduction with your local buyer."
            ),
            "minimum_info_needed": [
                "Log local mandi offer in Observations",
                "Verify moisture % and grading before sale",
            ],
        }

    @classmethod
    def resolve_yield(
        cls,
        field: models.FieldModel,
        db: Optional[Session] = None,
        weather_ctx: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        YIELD Fallback Hierarchy:
        1. Farmer-calibrated historical yield + field observations + NDVI
        2. Weather, crop stage (GDD), area and satellite NDVI-supported range
        3. Regional ICAR / TNAU benchmark scenario estimates
        """
        crop_type = getattr(field, "crop_type", None) or "Paddy (Rice)"
        if db is not None:
            allowed, gate = LandValidationService.ensure_field_validated_for_analysis(field, db)
            if not allowed and gate is not None:
                return build_variable_assessment(
                    variable="yield_outlook",
                    value=None,
                    display_value=f"Restricted ({gate['land_validation_status']})",
                    unit="tonnes/ha",
                    information_type=InformationType.UNKNOWN,
                    source="GeoPulse Land Suitability Gate",
                    timestamp=_now_utc_iso(),
                    estimation_method="Blocked: Yield predictions are disabled for non-agricultural or unverified boundaries.",
                    confidence_level="LOW",
                    confidence_score=0.10,
                    fallback_level=4,
                    assumptions=[],
                    caveats=[gate["farmer_message"]],
                    farmer_message=gate["farmer_message"],
                    minimum_info_needed=["Verified agricultural parcel boundary"],
                    extra={
                        "suitability_blocked": True,
                        "land_validation_status": gate["land_validation_status"],
                        "per_ha_low": None,
                        "per_ha_expected": None,
                        "per_ha_high": None,
                        "field_total_low_tonnes": None,
                        "field_total_expected_tonnes": None,
                        "field_total_high_tonnes": None,
                    },
                )

        area_acres = float(getattr(field, "area_acres", 0.0) or 0.0)
        area_ha = area_acres / 2.47105 if area_acres > 0 else 0.0
        bench = _YIELD_BENCHMARKS_TONNES_PER_HA.get(_crop_key(crop_type), _YIELD_BENCHMARKS_TONNES_PER_HA["default"])

        y_obs = _latest_observation(db, field.id, ("yield_record",), max_age_days=365)
        sat = None
        if db is not None and field.id:
            sat = (
                db.query(models.SatelliteRecordModel)
                .filter(
                    models.SatelliteRecordModel.field_id == field.id,
                    models.SatelliteRecordModel.is_sample == False,  # noqa: E712
                )
                .order_by(models.SatelliteRecordModel.id.desc())
                .first()
            )
        ndvi = float(sat.ndvi_value) if sat and sat.ndvi_value is not None else None
        has_sowing = bool(getattr(field, "sowing_date", None))

        # Adjustment factor from NDVI vigor when observed (strictly labeled as model scenario, NOT measured grain weight)
        vigor_factor = 1.0
        if ndvi is not None:
            if ndvi >= 0.65:
                vigor_factor = 1.05
            elif ndvi >= 0.40:
                vigor_factor = 0.95
            else:
                vigor_factor = 0.78

        if y_obs and y_obs.observed_value is not None and y_obs.observed_value > 0:
            prior_t_ha = float(y_obs.observed_value)
            est_low = round(prior_t_ha * vigor_factor * 0.88, 2)
            est_mid = round(prior_t_ha * vigor_factor, 2)
            est_high = round(prior_t_ha * vigor_factor * 1.10, 2)
            tier = 1
            conf_lvl, conf_score = _cap_confidence("MODERATE", 0.74 if ndvi is not None else 0.62, "MODERATE", 0.78)
            info_type = InformationType.MODEL_ESTIMATED
            src = f"Farmer Prior Yield ({prior_t_ha} t/ha) + Satellite NDVI Adjustment"
            assumptions = [f"Anchored to farmer-reported prior parcel yield ({prior_t_ha} t/ha)."]
            missing = [] if ndvi is not None else ["Cloud-free Sentinel-2 NDVI scan"]
        elif ndvi is not None or has_sowing:
            est_low = round(bench["low"] * vigor_factor, 2)
            est_mid = round(bench["expected"] * vigor_factor, 2)
            est_high = round(bench["high"] * vigor_factor, 2)
            tier = 2
            has_both = ndvi is not None and has_sowing
            conf_lvl, conf_score = _cap_confidence(
                "MODERATE" if has_both else "LOW",
                0.62 if has_both else 0.46,
                "MODERATE",
                0.68,
            )
            info_type = InformationType.MODEL_ESTIMATED
            src = f"{bench['ref']} + Field Telemetry"
            assumptions = ["Scenario band only; weather shocks at flowering can reduce realized harvest."]
            missing = []
            if ndvi is None:
                missing.append("Cloud-free satellite NDVI observation")
            if not has_sowing:
                missing.append("Confirmed sowing date")
        else:
            est_low, est_mid, est_high = bench["low"], bench["expected"], bench["high"]
            tier = 3
            conf_lvl, conf_score = "LOW", 0.34
            info_type = InformationType.HISTORICAL
            src = f"{bench['ref']} (Regional Scenario Benchmark)"
            assumptions = ["Sowing date and optical NDVI missing; regional benchmark range used."]
            missing = ["Sowing date", "Cloud-free satellite NDVI", "Prior season parcel yield"]

        total_low = round(est_low * area_ha, 2) if area_ha > 0 else None
        total_mid = round(est_mid * area_ha, 2) if area_ha > 0 else None
        total_high = round(est_high * area_ha, 2) if area_ha > 0 else None
        total_text = f"{total_low}–{total_high} tonnes across {area_acres:.1f} ac" if total_low is not None else "Parcel area required for total tonnage"

        return build_variable_assessment(
            variable="yield_outlook",
            value=est_mid,
            display_value=f"{est_low}–{est_high} {bench['unit']}",
            unit=bench["unit"],
            information_type=info_type,
            source=src,
            timestamp=sat.recorded_date if sat else _now_utc_iso(),
            estimation_method="Scenario band scaled from ICAR/TNAU reference and available field NDVI/history.",
            confidence_level=conf_lvl,
            confidence_score=conf_score,
            fallback_level=tier,
            assumptions=assumptions,
            caveats=["Indicative range only, not a guaranteed harvest measurement."],
            farmer_message=f"Estimated {crop_type} scenario: {est_low}–{est_high} {bench['unit']} ({total_text}).",
            minimum_info_needed=missing,
            extra={
                "per_ha_low": est_low,
                "per_ha_expected": est_mid,
                "per_ha_high": est_high,
                "field_total_low_tonnes": total_low,
                "field_total_expected_tonnes": total_mid,
                "field_total_high_tonnes": total_high,
            },
        )

    @classmethod
    def resolve_irrigation(
        cls,
        field: models.FieldModel,
        *,
        irrigation_method: str = "drip",
        soil_type: Optional[str] = None,
        growth_stage: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """Compute FAO-56 irrigation guidance using soil-moisture & weather fallback hierarchies."""
        if db is not None:
            allowed, gate = LandValidationService.ensure_field_validated_for_analysis(field, db)
            if not allowed and gate is not None:
                rec = build_recommendation(
                    domain="irrigation",
                    action="Verify cultivated agricultural boundary before watering calculations.",
                    reason=gate["farmer_message"],
                    timing="Once valid farmland boundary is confirmed",
                    estimated_quantity=None,
                    expected_benefit="Avoids generating irrigation schedules for built-up or unverified parcels.",
                    risks_and_conditions="Watering guidance is restricted until parcel suitability is AGRICULTURAL.",
                    confidence_level="LOW",
                    confidence_score=0.10,
                    information_type=InformationType.UNKNOWN,
                    sources_used=["GeoPulse Land Suitability Gate"],
                    assumptions=[],
                    minimum_info_needed=["Valid agricultural field boundary"],
                    farmer_message=gate["farmer_message"],
                    provisional=True,
                )
                return {
                    "field_area_ha": 0.0,
                    "field_area_acres": float(getattr(field, "area_acres", 0.0) or 0.0),
                    "crop": field.crop_type,
                    "growth_stage": "restricted",
                    "daily_crop_water_demand_mm": 0.0,
                    "current_moisture_pct": 0.0,
                    "irrigation_recommendation": f"RESTRICTED ({gate['land_validation_status']})",
                    "action_explanation": gate["farmer_message"],
                    "recommended_timing": "Draw or verify a cultivated field boundary first",
                    "recommended_depth_mm": 0.0,
                    "total_water_volume_litres": 0,
                    "total_water_volume_m3": 0.0,
                    "confidence": "Restricted (0%)",
                    "information_type": InformationType.UNKNOWN.value,
                    "fallback_level": 4,
                    "suitability_blocked": True,
                    "land_validation_status": gate["land_validation_status"],
                    "farmer_message": gate["farmer_message"],
                    "recommendation": rec,
                }

        actual_soil = soil_type or getattr(field, "soil_type", None) or "Loam"
        crop_obs = _latest_observation(db, field.id, ("crop_stage",), max_age_days=21)
        actual_stage = growth_stage or (_parse_payload(crop_obs).get("stage") if crop_obs else None)
        if not actual_stage and field.sowing_date:
            try:
                sown = datetime.strptime(field.sowing_date[:10], "%Y-%m-%d")
                das = (datetime.now(timezone.utc).replace(tzinfo=None) - sown).days
                actual_stage = (
                    "initial" if das < 20 else "mid_development" if das < 50 else "mid_flowering" if das < 85 else "late_maturity"
                )
            except Exception:
                actual_stage = "mid_flowering"
        actual_stage = actual_stage or "mid_flowering"

        weather_ctx = cls.resolve_weather(field.latitude, field.longitude, field=field, db=db)
        sm_ctx = cls.resolve_soil_moisture(field, db=db, weather_forecast=weather_ctx)

        et0 = float(weather_ctx.get("et0_fao_evapotranspiration_mm") or 4.2)
        rain_48h = float(weather_ctx.get("rain_next_48h_mm") or 0.0)
        rain_pop = float(weather_ctx.get("precipitation_probability_pct") or 20.0)
        moisture_pct = float(sm_ctx["value"])
        area_ha = round(float(field.area_acres or 0.0) / 2.47105, 3)

        calc = IrrigationEngine.calculate_irrigation(
            crop_type=field.crop_type,
            area_hectares=area_ha,
            current_moisture_pct=moisture_pct,
            et0_evapotranspiration_mm=et0,
            forecast_rain_next_48h_mm=rain_48h,
            growth_stage=actual_stage,
            soil_type=actual_soil,
            irrigation_method=irrigation_method or "drip",
            forecast_rain_probability_pct=rain_pop,
        )

        # Cascade confidence guard: combine weather tier + soil moisture tier
        cascaded = sm_ctx["fallback_level"] > 1 or weather_ctx["fallback_level"] > 1
        conf_lvl, conf_score = _cap_confidence(
            sm_ctx["confidence_level"],
            min(sm_ctx["confidence_score"], weather_ctx["confidence_score"]),
            "MODERATE" if cascaded else "HIGH",
            0.72 if cascaded else 0.92,
        )

        # Paddy Rice lowland standing-water & AWD awareness vs upland FAO-56 soil depletion
        crop_lower = (field.crop_type or "").lower()
        is_paddy = ("paddy" in crop_lower) or ("rice" in crop_lower)
        water_obs = _latest_observation(db, field.id, ("soil_moisture", "irrigation_event"), max_age_days=3)
        has_recent_field_water_check = bool(water_obs) or sm_ctx.get("information_type") in (
            InformationType.MEASURED.value,
            InformationType.USER_REPORTED.value,
        )

        combined_assumptions = list(dict.fromkeys(sm_ctx["assumptions"] + weather_ctx["assumptions"]))
        min_needed = list(dict.fromkeys(sm_ctx["minimum_info_needed"] + weather_ctx["minimum_info_needed"]))

        paddy_practice: Optional[Dict[str, Any]] = None
        if is_paddy:
            if actual_stage == "late_maturity":
                calc["recommended_depth_mm"] = 0.0
                calc["total_water_volume_litres"] = 0
                calc["total_water_volume_m3"] = 0.0
                calc["irrigation_recommendation"] = "NO IRRIGATION NEEDED"
                calc["recommended_timing"] = "Stop watering — drain excess standing water 10–15 days before harvest"
                water_needed_now = False
                est_qty = "0 L (Pre-harvest drain stage — stop pumping)"
                next_check_in = "Check grain dryness and bund drainage every 2–3 days before harvest"
                field_verification_steps = [
                    "Walk field bunds to confirm excess surface water is draining out cleanly.",
                    "Check panicles: if 80% of grains look straw-colored/golden, keep field dry for harvest.",
                ]
                action_text = "Stop irrigation and let paddy field drain before harvest."
                reason_text = (
                    f"Paddy rice in late maturity needs draining rather than extra water; soil estimates alone cannot replace a bund check ({rain_48h:.1f} mm rain forecast next 48 h)."
                )
                risks_text = "Keeping stagnant water late into maturity delays uniform ripening and bogs down harvesters."
                target_water = "Drain standing water gradually (no fresh flooding)"
            else:
                target_water = (
                    "2–5 cm shallow standing water (critical flowering / grain fill)"
                    if actual_stage == "mid_flowering"
                    else "2–3 cm shallow standing water (or Alternate Wetting & Drying without deep cracks)"
                )
                rain_hold = rain_48h >= 5.0
                water_needed_now = bool((not rain_hold) and calc["total_water_volume_litres"] > 0)
                if rain_hold:
                    est_qty = "0 L (Wait for forecasted rain before topping up paddy)"
                    next_check_in = "Check bund water level right after rain passes (24–48 hours)"
                    action_text = f"Hold pumping today — {rain_48h:.1f} mm rain expected in 48 hours."
                elif area_ha <= 0:
                    est_qty = None
                    next_check_in = "Check bund water depth today and add field size for pump volume"
                    action_text = "Check paddy standing water depth before irrigating (field area needed for volume)."
                elif calc["total_water_volume_litres"] > 0:
                    est_qty = f"Up to {calc['total_water_volume_litres']:,} L ({calc['recommended_depth_mm']} mm) ONLY if standing water has dried out"
                    next_check_in = "Check paddy water level again tomorrow morning"
                    action_text = (
                        f"Check bunds first: top up {target_water} ONLY if water has disappeared and soil shows hairline cracks."
                    )
                else:
                    est_qty = "0 L (Soil estimate shows adequate moisture today)"
                    next_check_in = "Re-check standing water on field bunds in 2 days"
                    action_text = "No pumping needed if shallow water or wet mud remains."

                soil_perc_note = (
                    "Sandy/lighter soil loses standing paddy water faster through seepage — inspect bunds more often."
                    if "sand" in actual_soil.lower()
                    else "Clay/heavy paddy soil holds puddled water well; avoid over-filling bunds before rain."
                )
                field_verification_steps = [
                    "Walk into 2–3 spots of your paddy plot: see if 2–5 cm of standing water is already present.",
                    "If water has subsided, check whether mud is still soft or showing fine hairline cracks before pumping.",
                    soil_perc_note,
                ]
                if not has_recent_field_water_check:
                    min_needed = list(dict.fromkeys(["Current paddy standing water check (cm or dry cracks)"] + min_needed))
                    combined_assumptions.append(
                        "Paddy bund standing-water depth was not measured directly; guidance uses regional soil water balance as a backup."
                    )
                reason_text = (
                    f"Lowland paddy needs {target_water} during {actual_stage.replace('_', ' ')}, adjusted for {actual_soil} soil and {rain_48h:.1f} mm expected rain."
                )
                risks_text = (
                    "Do not pump blindly from soil % estimates if water is already standing in your bunds; flush excess water before storms."
                )

            paddy_practice = {
                "is_paddy": True,
                "stage": actual_stage,
                "target_standing_water": target_water,
                "standing_water_observed": has_recent_field_water_check,
                "practice_note": (
                    "Paddy uses bund standing-water or Alternate Wetting & Drying (AWD) checks rather than upland root-zone % alone."
                ),
            }
            farmer_msg = (
                f"{sm_ctx['farmer_message']} {action_text} "
                + ("Standing water depth was not recently reported—check your bunds before starting the pump." if not has_recent_field_water_check and actual_stage != "late_maturity" else "")
            ).strip()
        else:
            # Upland crops: clear yes/no, litres/mm, next check, field verification
            rain_hold = rain_48h >= 5.0
            water_needed_now = bool((not rain_hold) and calc["total_water_volume_litres"] > 0)
            if area_ha <= 0:
                est_qty = None if calc["total_water_volume_litres"] > 0 else "0 L (No watering needed today)"
            else:
                est_qty = (
                    f"{calc['total_water_volume_litres']:,} L ({calc['recommended_depth_mm']} mm)"
                    if calc["total_water_volume_litres"] > 0
                    else "0 L (No watering needed today)"
                )
            next_check_in = (
                "Check topsoil after rain in 24–48 hours"
                if rain_hold
                else ("Check soil 10 cm deep tomorrow afternoon" if water_needed_now else "Check soil 10 cm deep in 2–3 days")
            )
            field_verification_steps = [
                "Dig 10–15 cm beside a crop root and squeeze a handful of soil: if it crumbles dry, watering is due; if it sticks moist, wait.",
                "Check morning leaf rolling and verify drip/furrow channels are open before pumping.",
            ]
            action_text = f"{calc['irrigation_recommendation']} ({calc['recommended_timing']})"
            reason_text = calc.get("action_explanation", "Weather demand minus expected rainfall for your soil type.")
            risks_text = (
                "Because moisture is estimated from weather and soil type (not a physical probe), always feel topsoil 10–15 cm deep before high-volume pumping."
                if not has_recent_field_water_check
                else "Inspect drip emitters or furrows before watering to prevent uneven runoff."
            )
            farmer_msg = (
                f"{sm_ctx['farmer_message']} "
                + (
                    f"Hold watering because {rain_48h:.1f} mm rain is expected soon."
                    if rain_hold
                    else calc.get("action_explanation", "")
                )
            ).strip()

        confidence_plain = (
            "Confirmed by your field soil sensor"
            if sm_ctx.get("information_type") == InformationType.MEASURED.value
            else (
                "Adjusted using your recent field report"
                if sm_ctx.get("information_type") == InformationType.USER_REPORTED.value
                else "Estimated from local weather forecast & soil type — check field before pumping"
            )
        )

        rec = build_recommendation(
            domain="irrigation",
            action=action_text,
            reason=reason_text,
            timing=calc.get("recommended_timing", "Early morning (06:00–08:30 AM)"),
            estimated_quantity=est_qty,
            expected_benefit="Matches crop-stage water needs while avoiding wasted pumping or waterlogging.",
            risks_and_conditions=risks_text,
            confidence_level=conf_lvl,
            confidence_score=conf_score,
            information_type=InformationType(sm_ctx["information_type"]),
            sources_used=[sm_ctx["source"], weather_ctx["source"], "FAO-56 Water Balance"],
            assumptions=combined_assumptions,
            minimum_info_needed=min_needed,
            farmer_message=farmer_msg,
            provisional=conf_lvl in ("LOW", "VERY_LOW") or (is_paddy and not has_recent_field_water_check),
        )
        calc["confidence"] = f"{conf_lvl.title()} — {confidence_plain}"
        calc["farmer_confidence_summary"] = confidence_plain
        calc["is_paddy_crop"] = is_paddy
        calc["water_needed_now"] = water_needed_now
        calc["next_check_in"] = next_check_in
        calc["field_verification_steps"] = field_verification_steps
        if paddy_practice:
            calc["paddy_water_practice"] = paddy_practice
        calc["action_explanation"] = farmer_msg
        calc["information_type"] = sm_ctx["information_type"]
        calc["fallback_level"] = max(sm_ctx["fallback_level"], weather_ctx["fallback_level"])
        calc["sources_used"] = rec["sources_used"]
        calc["assumptions"] = combined_assumptions
        calc["minimum_info_needed"] = min_needed
        calc["recommendation"] = rec
        logger.info(
            "[UnifiedAI] irrigation field_id=%s sm_tier=%s wx_tier=%s confidence=%s",
            field.id, sm_ctx["fallback_level"], weather_ctx["fallback_level"], conf_lvl,
        )
        return calc

    @classmethod
    def build_unified_field_advisory(
        cls,
        field: models.FieldModel,
        db: Session,
        question: Optional[str] = None,
        language: str = "en",
    ) -> Dict[str, Any]:
        """
        Single centralized entry point unifying all 9 agricultural context pillars:
        weather, satellite, soil, crop/stage, irrigation, fertilizer, regional knowledge,
        market context, and farmer observations.
        """
        allowed, gate = LandValidationService.ensure_field_validated_for_analysis(field, db)
        if not allowed and gate is not None:
            restricted_rec = build_recommendation(
                domain="land_validation",
                action="Mark or update your boundary over cultivated agricultural land.",
                reason=gate["farmer_message"],
                timing="Before requesting crop, water, or fertilizer recommendations",
                estimated_quantity=None,
                expected_benefit="Ensures agricultural recommendations apply only to true farmland.",
                risks_and_conditions="Crop recommendations remain paused for built-up, mixed, or unverified parcels.",
                confidence_level="LOW",
                confidence_score=0.10,
                information_type=InformationType.UNKNOWN,
                sources_used=["GeoPulse Land Suitability Gate"],
                assumptions=[],
                minimum_info_needed=["Verified agricultural boundary"],
                farmer_message=gate["farmer_message"],
                provisional=True,
            )
            return {
                "status": "RESTRICTED",
                "suitability_blocked": True,
                "land_validation_status": gate["land_validation_status"],
                "field_id": field.id,
                "field_name": field.name,
                "crop_type": field.crop_type,
                "soil_type": field.soil_type or "Loam",
                "area_acres": field.area_acres,
                "generated_at": _now_utc_iso(),
                "variables": {},
                "recommendations": {"land_validation": restricted_rec},
                "ai_advisory": {
                    "question": question or "Field status summary",
                    "answer": gate["farmer_message"],
                    "information_type": InformationType.UNKNOWN.value,
                    "primary_recommendation": restricted_rec,
                    "confidence_level": "LOW",
                    "confidence_score": 0.10,
                    "sources_used": ["GeoPulse Land Suitability Gate"],
                    "minimum_info_needed": ["Valid agricultural field boundary"],
                },
            }

        weather_ctx = cls.resolve_weather(field.latitude, field.longitude, field=field, db=db)
        sm_ctx = cls.resolve_soil_moisture(field, db=db, weather_forecast=weather_ctx)
        irrig = cls.resolve_irrigation(field, db=db)
        sat = (
            db.query(models.SatelliteRecordModel)
            .filter(
                models.SatelliteRecordModel.field_id == field.id,
                models.SatelliteRecordModel.is_sample == False,  # noqa: E712
            )
            .order_by(models.SatelliteRecordModel.id.desc())
            .first()
        )
        vigor = sat.health_status if sat and sat.health_status else "Moderate"
        fert = cls.resolve_fertilizer(
            crop_type=field.crop_type,
            area_acres=field.area_acres or 0.0,
            vigor_status=vigor,
            soil_dryness="Dry" if float(sm_ctx["value"]) < 40 else "Normal",
            soil_texture=field.soil_type or "Loam",
            field=field,
            db=db,
        )
        market = cls.resolve_market(commodity=field.crop_type, field=field, db=db)
        yield_ctx = cls.resolve_yield(field, db=db, weather_ctx=weather_ctx)
        spray = evaluate_spray_safety(
            wind_kmh=float(weather_ctx.get("wind_speed_kmh") or 10.0),
            rain_prob_pct=float(weather_ctx.get("precipitation_probability_pct") or 15.0),
            temp_c=float(weather_ctx.get("temperature_c") or 29.0),
            humidity_pct=float(weather_ctx.get("humidity_percent") or 65.0),
            crop_type=field.crop_type or "general",
            wind_gusts_kmh=float(weather_ctx.get("wind_gusts_kmh") or weather_ctx.get("wind_speed_kmh") or 12.0),
        )
        knowledge = AgriculturalKnowledgeService.get_crop_advisory(field.crop_type or "Paddy")

        observations = (
            db.query(models.FarmerObservationModel)
            .filter(models.FarmerObservationModel.field_id == field.id)
            .order_by(models.FarmerObservationModel.recorded_at.desc())
            .limit(5)
            .all()
        )

        # Vegetation Variable
        if sat and sat.ndvi_value is not None:
            veg_var = build_variable_assessment(
                variable="crop_health_ndvi",
                value=sat.ndvi_value,
                display_value=f"{sat.ndvi_value:.2f} ({sat.health_status})",
                unit="NDVI index",
                information_type=InformationType.OBSERVED,
                source=sat.disclaimer or "Copernicus / ISRO STAC Optical Band Ratio",
                timestamp=sat.recorded_date,
                estimation_method="Cloud-masked NIR/Red vegetation reflectance ratio over parcel polygon.",
                confidence_level="HIGH",
                confidence_score=0.85,
                fallback_level=1,
                assumptions=["Clear pixels inside parcel polygon represent crop canopy."],
                caveats=["Optical NDVI saturates in dense late-stage canopies and cannot inspect soil nutrients."],
                farmer_message=f"Latest satellite pass ({sat.recorded_date}) measured NDVI {sat.ndvi_value:.2f} ({sat.health_status}).",
                minimum_info_needed=[],
            )
        else:
            veg_var = build_variable_assessment(
                variable="crop_health_ndvi",
                value=None,
                display_value="Unavailable (Cloud Cover / Pending Pass)",
                unit="NDVI index",
                information_type=InformationType.UNKNOWN,
                source="Satellite Optical Pipeline",
                timestamp=_now_utc_iso(),
                estimation_method="No cloud-free optical observation available yet; agronomic rules rely on weather & stage.",
                confidence_level="LOW",
                confidence_score=0.35,
                fallback_level=2,
                assumptions=["Cloud cover or small parcel size prevented direct NDVI extraction."],
                caveats=["Never substitute sample NDVI when satellite passes are obstructed."],
                farmer_message=(
                    "No recent cloud-free satellite image is available for this field yet. "
                    "GeoPulse is guiding crop care using weather, sowing stage, and regional ICAR practices."
                ),
                minimum_info_needed=["Wait for next cloud-free Sentinel-2/LISS-III pass", "Log field leaf condition in Observations"],
            )

        spray_rec = build_recommendation(
            domain="spraying",
            action="Safe Spray Window Open" if spray["is_safe_now"] else "Postpone Chemical / Foliar Spraying",
            reason=spray["verdict"],
            timing="Early morning (06:00–09:00 AM) or calm evening window" if spray["is_safe_now"] else "Wait for wind < 15 km/h & low rain risk",
            estimated_quantity="Follow pesticide label dosage strictly",
            expected_benefit="Minimizes spray drift, leaf scorch (Delta T), and rain wash-off.",
            risks_and_conditions=spray.get("verdict_ta", "") if language == "ta" else "Always follow product label & local agricultural officer advice.",
            confidence_level=weather_ctx["confidence_level"],
            confidence_score=weather_ctx["confidence_score"],
            information_type=InformationType(weather_ctx["information_type"]),
            sources_used=[weather_ctx["source"], "Stull (2011) Psychrometric Delta T"],
            assumptions=weather_ctx["assumptions"],
            minimum_info_needed=weather_ctx["minimum_info_needed"],
            farmer_message=spray["verdict"],
            provisional=weather_ctx["fallback_level"] > 1,
        )

        # Grounded AI Synthesis for natural-language questions (never invents numeric thresholds!)
        ai_answer = cls._synthesize_ai_response(
            field=field,
            question=question,
            language=language,
            weather_ctx=weather_ctx,
            sm_ctx=sm_ctx,
            irrig_rec=irrig["recommendation"],
            fert_rec=fert["recommendation"],
            spray_rec=spray_rec,
            yield_ctx=yield_ctx,
            market=market,
            knowledge=knowledge,
            observations=observations,
        )

        logger.info(
            "[UnifiedAI] synthesis field_id=%s sm_tier=%s wx_tier=%s fert_tier=%s mkt_tier=%s yield_tier=%s",
            field.id, sm_ctx["fallback_level"], weather_ctx["fallback_level"],
            fert["fallback_level"], market["fallback_level"], yield_ctx["fallback_level"],
        )

        return {
            "status": "SUCCESS",
            "field_id": field.id,
            "field_name": field.name,
            "crop_type": field.crop_type,
            "soil_type": field.soil_type or "Loam",
            "area_acres": field.area_acres,
            "generated_at": _now_utc_iso(),
            "variables": {
                "weather": {k: weather_ctx[k] for k in ("value", "display_value", "unit", "information_type", "source", "timestamp", "confidence_level", "confidence_score", "fallback_level", "assumptions", "farmer_message", "minimum_info_needed")},
                "soil_moisture": sm_ctx,
                "crop_health": veg_var,
                "yield_outlook": yield_ctx,
                "market": {
                    "variable": "market_price",
                    "value": market["modal_price_per_quintal"],
                    "display_value": f"Rs {market['modal_price_per_quintal']:.0f}/q",
                    "unit": "INR / Quintal",
                    "information_type": market["information_type"],
                    "source": market["source"],
                    "timestamp": market["timestamp"],
                    "confidence_level": market["confidence_level"],
                    "confidence_score": market["confidence_score"],
                    "fallback_level": market["fallback_level"],
                    "farmer_message": market["farmer_message"],
                    "minimum_info_needed": market["minimum_info_needed"],
                    "min_price": market["min_price"],
                    "max_price": market["max_price"],
                    "trend_summary": market["trend_summary"],
                },
            },
            "recommendations": {
                "irrigation": irrig["recommendation"],
                "spraying": spray_rec,
                "fertilizer": fert["recommendation"],
            },
            "irrigation_detail": {
                "is_paddy_crop": irrig.get("is_paddy_crop", False),
                "water_needed_now": irrig.get("water_needed_now", False),
                "growth_stage": irrig.get("growth_stage"),
                "recommended_depth_mm": irrig.get("recommended_depth_mm"),
                "total_water_volume_litres": irrig.get("total_water_volume_litres"),
                "total_water_volume_m3": irrig.get("total_water_volume_m3"),
                "daily_crop_water_demand_mm": irrig.get("daily_crop_water_demand_mm"),
                "next_check_in": irrig.get("next_check_in"),
                "field_verification_steps": irrig.get("field_verification_steps", []),
                "paddy_water_practice": irrig.get("paddy_water_practice"),
                "farmer_confidence_summary": irrig.get("farmer_confidence_summary"),
            },
            "fertilizer_detail": {
                "urea_total_kg": fert.get("urea_total_kg", 0.0),
                "dap_total_kg": fert.get("dap_total_kg", 0.0),
                "mop_total_kg": fert.get("mop_total_kg", 0.0),
                "urea_per_acre_kg": fert.get("urea_per_acre_kg", 0.0),
                "dap_per_acre_kg": fert.get("dap_per_acre_kg", 0.0),
                "mop_per_acre_kg": fert.get("mop_per_acre_kg", 0.0),
                "schedule": fert.get("schedule", []),
                "safety_tips": fert.get("safety_tips", []),
            },
            "spraying_detail": {
                "is_safe_now": spray.get("is_safe_now", True),
                "verdict": spray.get("verdict"),
                "recommended_hours": spray.get("recommended_hours", []),
                "cautions": spray.get("cautions", []),
            },
            "recent_observations_count": len(observations),
            "official_knowledge_source": knowledge["official_source"],
            "government_helpline": knowledge["government_helpline"],
            "ai_advisory": ai_answer,
        }

    @staticmethod
    def _synthesize_ai_response(
        *,
        field: models.FieldModel,
        question: Optional[str],
        language: str,
        weather_ctx: Dict[str, Any],
        sm_ctx: Dict[str, Any],
        irrig_rec: Dict[str, Any],
        fert_rec: Dict[str, Any],
        spray_rec: Dict[str, Any],
        yield_ctx: Dict[str, Any],
        market: Dict[str, Any],
        knowledge: Dict[str, Any],
        observations: List[models.FarmerObservationModel],
    ) -> Dict[str, Any]:
        """Compose a deterministic, citation-backed answer matching the farmer's question topic."""
        q_lower = (question or "").lower()
        used_sources = list(dict.fromkeys(
            irrig_rec["sources_used"] + fert_rec["sources_used"] + [market["source"], knowledge["official_source"]]
        ))
        missing_all = list(dict.fromkeys(
            irrig_rec["minimum_info_needed"] + fert_rec["minimum_info_needed"] + yield_ctx["minimum_info_needed"]
        ))

        if any(w in q_lower for w in ("water", "irrigat", "moisture", "dry", "தண்ணீர்", "பாசனம்")):
            primary_rec = irrig_rec
        elif any(w in q_lower for w in ("spray", "wind", "pesticide", "fungicide", "pest", "தெளி", "பூச்சி")):
            primary_rec = spray_rec
        elif any(w in q_lower for w in ("fert", "urea", "dap", "npk", "nutrient", "உரம்")):
            primary_rec = fert_rec
        elif any(w in q_lower for w in ("price", "market", "mandi", "sell", "விலை", "மண்டி")):
            primary_rec = build_recommendation(
                domain="market",
                action=market["farmer_message"],
                reason=f"Derived from {market['source']} ({market['trend_summary']}).",
                timing="Compare local APMC bid after checking moisture/grade deductions",
                estimated_quantity=f"Rs {market['min_price']:.0f}–Rs {market['max_price']:.0f}/quintal",
                expected_benefit="Helps benchmark local buyer offers against historical regional prices.",
                risks_and_conditions="Actual farm-gate settlement varies with moisture %, foreign matter, and transport cost.",
                confidence_level=market["confidence_level"],
                confidence_score=market["confidence_score"],
                information_type=InformationType(market["information_type"]),
                sources_used=[market["source"]],
                assumptions=["Subject to parcel grain grade and moisture."],
                minimum_info_needed=market["minimum_info_needed"],
                farmer_message=market["farmer_message"],
                provisional=market["fallback_level"] > 1,
            )
        elif any(w in q_lower for w in ("yield", "harvest", "ton", "மகசூல்", "அறுவடை")):
            primary_rec = build_recommendation(
                domain="yield",
                action=yield_ctx["farmer_message"],
                reason=f"Scenario modeled from {yield_ctx['source']}.",
                timing="Review again after vegetative peak / pre-harvest passes",
                estimated_quantity=yield_ctx["display_value"],
                expected_benefit="Supports realistic storage and market planning without false certainty.",
                risks_and_conditions="Weather anomalies or pest pressure during flowering can lower actual harvest.",
                confidence_level=yield_ctx["confidence_level"],
                confidence_score=yield_ctx["confidence_score"],
                information_type=InformationType(yield_ctx["information_type"]),
                sources_used=[yield_ctx["source"]],
                assumptions=yield_ctx["assumptions"],
                minimum_info_needed=yield_ctx["minimum_info_needed"],
                farmer_message=yield_ctx["farmer_message"],
                provisional=True,
            )
        else:
            primary_rec = irrig_rec

        obs_note = (
            f"Incorporating {len(observations)} recent farmer observation(s) on {field.name}."
            if observations
            else "No manual field observations logged yet; you can record soil/crop updates anytime to sharpen confidence."
        )

        summary_en = (
            f"Summary for {field.name} ({field.crop_type}, {field.area_acres:.1f} ac):\n"
            f"- Today's Action: {primary_rec['action']}\n"
            f"- Why: {primary_rec['reason']}\n"
            f"- When: {primary_rec['timing']}\n"
            + (f"- Estimated Amount: {primary_rec['estimated_quantity']}\n" if primary_rec.get("estimated_quantity") else "")
            + f"- Check in Field: {obs_note}"
        )
        summary_ta = (
            f"{field.name} ({field.crop_type}) பரிந்துரை: {primary_rec['action']} | "
            f"நேரம்: {primary_rec['timing']}."
        )

        return {
            "question": question or "Full field agronomic brief",
            "answer": summary_ta if language == "ta" else summary_en,
            "answer_en": summary_en,
            "answer_ta": summary_ta,
            "information_type": InformationType.AI_INFERRED.value,
            "primary_recommendation": primary_rec,
            "confidence_level": primary_rec["confidence_level"],
            "confidence_score": primary_rec["confidence_score"],
            "sources_used": used_sources,
            "minimum_info_needed": missing_all[:4],
        }
