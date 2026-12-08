"""
Centralized, thread-safe ML Inference & Scientific Safety Orchestrator for GeoPulse.

Responsibilities:
- Lazy-load promoted .joblib artifacts and JSON Model Cards from backend/ml/registry/
- Never train on API requests; never crash unrelated API routes if artifacts/libs are missing
- Check out-of-distribution (OOD) feature bounds
- Enforce physical/agronomic safety constraints (FAO-56, Stull deltaT/wind, yield bounds)
- Return transparent model metadata, feature drivers, uncertainty bounds, and fallback flags
"""
from __future__ import annotations

import logging
import math
import threading
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from ml.config import INDIAN_AGRI_HUBS, PHYSICAL_BOUNDS, PROCESSED_DATA_DIR
from ml.explainability.attributions import check_feature_ood, extract_top_feature_drivers, inference_monitor
from ml.registry.manager import APPROVED_PROMOTION_STATUSES, list_all_model_cards, load_registered_estimator

logger = logging.getLogger("geopulse.ml.inference")


def _nearest_hub(lat: float, lon: float) -> Dict[str, Any]:
    best = INDIAN_AGRI_HUBS[0]
    best_d2 = 1e12
    for h in INDIAN_AGRI_HUBS:
        d2 = (float(lat) - h["lat"]) ** 2 + (float(lon) - h["lon"]) ** 2
        if d2 < best_d2:
            best_d2 = d2
            best = h
    return best


@lru_cache(maxsize=1)
def _load_district_climate_reference() -> Any:
    try:
        import pandas as pd
        p = PROCESSED_DATA_DIR / "crop_suitability_real.csv"
        if not p.exists():
            return None
        df = pd.read_csv(p)
        # Keep most recent district-level multi-year climate averages per district
        climate_cols = [c for c in df.columns if c.startswith(("ann_", "heat_", "wet_", "heavy_", "kharif_", "rabi_"))]
        grouped = df.groupby(["dist_code", "state_name", "dist_name"], as_index=False)[["latitude", "longitude"] + climate_cols].mean()
        return grouped
    except Exception:
        return None


def _nearest_climate_profile(lat: float, lon: float) -> Tuple[Dict[str, float], Dict[str, Any]]:
    ref = _load_district_climate_reference()
    if ref is None or ref.empty:
        # Sensible Tamil Nadu climatology anchor when processed table absent
        prof = {
            "latitude": float(lat),
            "longitude": float(lon),
            "ann_t2m_mean": 28.1,
            "ann_t2m_max_mean": 33.4,
            "ann_t2m_min_mean": 23.6,
            "ann_rain_mm": 960.0,
            "ann_rh2m_mean": 72.0,
            "ann_solar_mean": 19.2,
            "ann_gwetroot_mean": 0.56,
            "ann_gwettop_mean": 0.52,
            "heat_days_gt35": 95.0,
            "heat_days_gt38": 18.0,
            "wet_days_gt2mm": 64.0,
            "heavy_rain_days_gt25mm": 9.0,
            "kharif_rain_mm": 430.0,
            "kharif_t2m_mean": 29.2,
            "kharif_gwetroot_mean": 0.55,
            "rabi_rain_mm": 380.0,
            "rabi_t2m_mean": 26.2,
            "rabi_gwetroot_mean": 0.58,
            "kharif_rain_share": round(430.0 / 960.0, 4),
            "season_sm_diff": round(0.55 - 0.58, 4),
            "heat_stress_ratio": round(95.0 / 365.0, 4),
        }
        return prof, {"state_name": "Tamil Nadu", "dist_name": "Regional Reference", "distance_deg": 0.0}
    d2 = (ref["latitude"] - float(lat)) ** 2 + (ref["longitude"] - float(lon)) ** 2
    idx = int(d2.idxmin())
    row = ref.iloc[idx]
    prof = {c: float(row[c]) for c in ref.columns if c not in ("dist_code", "state_name", "dist_name")}
    prof["latitude"] = float(lat)
    prof["longitude"] = float(lon)
    prof.setdefault("kharif_rain_share", round(prof.get("kharif_rain_mm", 400.0) / max(prof.get("ann_rain_mm", 900.0), 1.0), 4))
    prof.setdefault("season_sm_diff", round(prof.get("kharif_gwetroot_mean", 0.5) - prof.get("rabi_gwetroot_mean", 0.5), 4))
    prof.setdefault("heat_stress_ratio", round(prof.get("heat_days_gt35", 60.0) / 365.0, 4))
    meta = {
        "state_name": str(row["state_name"]),
        "dist_name": str(row["dist_name"]),
        "distance_deg": round(float(math.sqrt(float(d2.iloc[idx]))), 3),
    }
    return prof, meta


class MLInferenceService:
    """Thread-safe model cache and safety-constrained inference facade."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._cache: Dict[str, Tuple[Any, Dict[str, Any]]] = {}

    def _get_model(self, model_name: str) -> Tuple[Optional[Any], Optional[Dict[str, Any]]]:
        with self._lock:
            if model_name in self._cache:
                return self._cache[model_name]
        try:
            bundle, card = load_registered_estimator(model_name)
        except Exception as exc:
            logger.warning("[ML Inference] Failed loading model %s: %s", model_name, exc)
            return None, None
        if bundle is not None and card is not None:
            with self._lock:
                self._cache[model_name] = (bundle, card)
        return bundle, card

    def clear_cache(self) -> None:
        with self._lock:
            self._cache.clear()

    def get_registry_overview(self) -> Dict[str, Any]:
        cards = list_all_model_cards()
        return {
            "total_registered_entries": len(cards),
            "approved_production_count": sum(1 for c in cards if c.get("promotion_status") in APPROVED_PROMOTION_STATUSES),
            "research_prototype_count": sum(1 for c in cards if "RESEARCH" in str(c.get("promotion_status", "")) or "HISTORICAL" in str(c.get("promotion_status", ""))),
            "pipeline_or_scientific_only_count": sum(
                1 for c in cards if c.get("promotion_status") in ("DATA_INSUFFICIENT_PIPELINE_READY", "SCIENTIFIC_ENGINE_PRESERVED")
            ),
            "monitoring": inference_monitor.snapshot(),
            "models": cards,
        }

    # ------------------------------------------------------------------
    # Engine A: Crop Suitability & Recommendation
    # ------------------------------------------------------------------
    def predict_crop_suitability(
        self,
        latitude: float,
        longitude: float,
        weather_ctx: Optional[Dict[str, Any]] = None,
        soil_type: str = "Loam",
        soil_npk: Optional[Dict[str, float]] = None,
    ) -> Dict[str, Any]:
        import pandas as pd

        bundle, card = self._get_model("crop_suitability_classifier")
        if bundle is None or card is None:
            inference_monitor.record("crop_recommendation", "crop_suitability_classifier", True, ["Model artifact unavailable"])
            return {
                "status": "FALLBACK",
                "ml_used": False,
                "fallback_used": True,
                "fallback_reason": "Crop suitability ML model artifact unavailable; using ICAR static crop catalog.",
                "recommendations": [
                    {"crop": "Rice", "suitability_score": 0.65, "confidence": "LOW"},
                    {"crop": "Groundnut", "suitability_score": 0.55, "confidence": "LOW"},
                ],
            }

        outside_india = not (6.0 <= float(latitude) <= 38.0 and 68.0 <= float(longitude) <= 98.0)
        climate_prof, geo_meta = _nearest_climate_profile(latitude, longitude)
        if weather_ctx and weather_ctx.get("temperature_c") is not None:
            # Blend current thermal hint gently into annual profile check only for OOD diagnostics
            cur_t = float(weather_ctx["temperature_c"])
            if cur_t < -5.0 or cur_t > 55.0:
                climate_prof["ann_t2m_mean"] = cur_t

        features_order = bundle["features"]
        ood_flags = check_feature_ood(climate_prof, bundle.get("training_bounds", {}))
        max_dist = float(bundle.get("max_district_distance_deg", 2.5))
        dist_deg = geo_meta.get("distance_deg")
        outside_envelope = outside_india or (dist_deg is not None and float(dist_deg) > max_dist)
        if outside_india:
            ood_flags.append(f"Coordinates ({latitude:.3f}, {longitude:.3f}) outside validated India training envelope (6-38N, 68-98E).")
        elif outside_envelope:
            ood_flags.append(f"Nearest ICRISAT climate reference ({geo_meta['dist_name']}) is {dist_deg:.2f} deg away (> {max_dist:.1f} deg regional envelope).")

        X = pd.DataFrame([{k: climate_prof[k] for k in features_order}])
        probs = bundle["estimator"].predict_proba(X)[0]
        classes = bundle["classes"]

        # Optional soil-type & Soil Health Card scientific suitability modifiers (transparent bonus)
        soil_low = (soil_type or "Loam").lower()
        ranked = []
        for idx, cls_name in enumerate(classes):
            p = float(probs[idx])
            adj = p
            notes: List[str] = []
            if "black" in soil_low and cls_name == "Cotton":
                adj = min(0.98, adj + 0.06)
                notes.append("Black cotton (Vertisol) soil boosts Cotton agronomic fit")
            elif "sand" in soil_low and cls_name == "Groundnut":
                adj = min(0.98, adj + 0.06)
                notes.append("Well-drained sandy loam favors Groundnut pod development")
            elif "clay" in soil_low and cls_name in ("Rice", "Sugarcane"):
                adj = min(0.98, adj + 0.04)
                notes.append("Water-retentive clay loam supports Rice/Sugarcane hydrology")
            if soil_npk and soil_npk.get("available_n") is not None and float(soil_npk["available_n"]) < 240.0 and cls_name == "Groundnut":
                adj = min(0.98, adj + 0.05)
                notes.append("Low Soil Health Card nitrogen favors N-fixing legume Groundnut")
            ranked.append(
                {
                    "crop": "Paddy (Rice)" if cls_name == "Rice" else cls_name,
                    "raw_crop_key": cls_name,
                    "ml_probability": round(p, 4),
                    "suitability_score": round(adj, 4),
                    "agronomic_notes": notes,
                }
            )
        ranked.sort(key=lambda r: r["suitability_score"], reverse=True)
        inference_monitor.record("crop_recommendation", "crop_suitability_classifier", outside_envelope, ood_flags, constraint_adjusted=bool(soil_type or soil_npk))

        return {
            "status": "SUCCESS" if not outside_envelope else "OUT_OF_TRAINING_ENVELOPE_FALLBACK",
            "ml_used": True,
            "model_status": card.get("promotion_status"),
            "data_scope": "REGIONAL_CLIMATE_ENVELOPE",
            "model_name": "crop_suitability_classifier",
            "model_version": card.get("version"),
            "algorithm": card.get("algorithm"),
            "training_dataset": card.get("training_dataset"),
            "evaluation_summary": {
                "test_accuracy": card["test_metrics"]["accuracy"],
                "test_top2_accuracy": card["test_metrics"].get("top2_accuracy"),
                "test_macro_f1": card["test_metrics"]["macro_f1"],
                "unseen_district_accuracy": (card.get("unseen_district_spatiotemporal_cv") or {}).get("mean_accuracy"),
                "cross_state_accuracy": (card.get("geographic_group_cv") or {}).get("mean_accuracy"),
            },
            "reference_district": geo_meta,
            "top_recommendation": ranked[0]["crop"],
            "confidence": round(ranked[0]["ml_probability"], 4),
            "ranked_crops": ranked,
            "top_feature_drivers": card.get("top_feature_drivers", [])[:4],
            "ood_flags": ood_flags,
            "fallback_used": outside_envelope,
            "scientific_constraint_applied": True,
            "note": (
                "Pure-climate probabilities calibrated on real ICRISAT 1990-2017 district regimes & NASA POWER climate "
                "(lat/lon removed in v2.0.0); adjusted transparently for parcel soil texture and Soil Health Card inputs when provided."
            ),
        }

    # ------------------------------------------------------------------
    # Engine E: District-Scale Crop Yield Regression
    # ------------------------------------------------------------------
    @staticmethod
    def _map_yield_crop(crop_type: str) -> Optional[str]:
        low = (crop_type or "").lower()
        if any(k in low for k in ("rice", "paddy")):
            return "Rice"
        if "wheat" in low:
            return "Wheat"
        if any(k in low for k in ("groundnut", "peanut")):
            return "Groundnut"
        if "sugarcane" in low:
            return "Sugarcane"
        if "cotton" in low:
            return "Cotton"
        return None

    def predict_yield(
        self,
        crop_type: str,
        latitude: float,
        longitude: float,
        area_ha: float,
        prior_yield_t_ha: Optional[float] = None,
        ndvi_value: Optional[float] = None,
    ) -> Dict[str, Any]:
        import pandas as pd

        mapped_crop = self._map_yield_crop(crop_type)
        bundle, card = self._get_model("crop_yield_regressor")
        if bundle is None or card is None or mapped_crop is None:
            reason = (
                f"Crop '{crop_type}' is outside the 5 ICRISAT-trained ML crops (Rice, Wheat, Groundnut, Sugarcane, Cotton)."
                if mapped_crop is None
                else "Yield ML model unavailable."
            )
            inference_monitor.record("yield_prediction", "crop_yield_regressor", True, [reason])
            return {"ml_used": False, "fallback_used": True, "fallback_reason": reason}

        outside_india = not (6.0 <= float(latitude) <= 38.0 and 68.0 <= float(longitude) <= 98.0)
        climate_prof, geo_meta = _nearest_climate_profile(latitude, longitude)
        crop_fallback = bundle["crop_fallback_means_t_ha"].get(mapped_crop, 2.5)
        anchor_prev = float(prior_yield_t_ha) if (prior_yield_t_ha is not None and prior_yield_t_ha > 0) else float(crop_fallback)

        row_dict = dict(climate_prof)
        row_dict["area_1000_ha"] = max(0.5, float(area_ha) / 1000.0)
        row_dict["prev_year_yield_t_ha"] = anchor_prev
        row_dict["hist_3yr_mean_yield_t_ha"] = anchor_prev
        row_dict["yield_momentum_ratio"] = 1.0
        row_dict["crop_type"] = mapped_crop
        row_dict["state_name"] = geo_meta["state_name"]

        ood_flags = check_feature_ood(row_dict, bundle.get("training_bounds", {}))
        if outside_india:
            ood_flags.append("Field coordinates outside India training bounds.")

        X = pd.DataFrame([{k: row_dict[k] for k in bundle["features"]}])
        raw_log = float(bundle["estimator"].predict(X)[0])
        pred_t_ha = float(np.expm1(raw_log))

        # Apply transparent NDVI canopy condition adjustment if measured Sentinel-2 NDVI exists
        constraint_applied = False
        if ndvi_value is not None:
            ndvi_f = float(ndvi_value)
            if ndvi_f < 0.35:
                pred_t_ha *= 0.85
                constraint_applied = True
            elif ndvi_f >= 0.70:
                pred_t_ha *= 1.05
                constraint_applied = True

        # Enforce hard physical ceiling per crop
        max_cap = PHYSICAL_BOUNDS["yield_t_ha_max"].get(mapped_crop.lower(), 12.0)
        clamped_pred = round(max(0.10, min(max_cap, pred_t_ha)), 2)
        if clamped_pred != round(pred_t_ha, 2):
            constraint_applied = True

        q90 = float(bundle.get("per_crop_q90_t_ha", {}).get(mapped_crop, 0.8))
        # Widen interval when farmer has not provided prior parcel yield weight
        eff_q90 = round(q90 * (1.15 if prior_yield_t_ha is None else 1.0), 2)
        low_t_ha = round(max(0.05, clamped_pred - eff_q90), 2)
        high_t_ha = round(min(max_cap, clamped_pred + eff_q90), 2)

        inference_monitor.record("yield_prediction", "crop_yield_regressor", outside_india, ood_flags, constraint_adjusted=constraint_applied)
        crop_metrics = (card.get("per_crop_test_metrics") or {}).get(mapped_crop, card.get("test_metrics_overall", {}))
        return {
            "ml_used": True,
            "fallback_used": outside_india,
            "model_status": card.get("promotion_status"),
            "prediction_scope": "DISTRICT_SCALE_BENCHMARK",
            "is_parcel_measured": False,
            "model_name": "crop_yield_regressor",
            "model_version": card.get("version"),
            "algorithm": card.get("algorithm"),
            "mapped_crop": mapped_crop,
            "reference_district": geo_meta,
            "per_ha_expected": clamped_pred,
            "per_ha_low": low_t_ha,
            "per_ha_high": high_t_ha,
            "conformal_90_halfwidth_t_ha": eff_q90,
            "prior_parcel_yield_supplied": prior_yield_t_ha is not None,
            "crop_test_metrics": {
                "mae_t_ha": crop_metrics.get("mae"),
                "r2": crop_metrics.get("r2"),
                "conformal_90_coverage": crop_metrics.get("conformal_90_coverage"),
            },
            "top_feature_drivers": card.get("top_feature_drivers", [])[:5],
            "ood_flags": ood_flags,
            "scientific_constraint_applied": constraint_applied,
        }

    # ------------------------------------------------------------------
    # Engines B & F: Root-Zone Soil Moisture Forecasting (t+1d & t+3d)
    # ------------------------------------------------------------------
    def predict_soil_moisture_horizon(
        self,
        latitude: float,
        longitude: float,
        current_sm_m3: float,
        weather_ctx: Dict[str, Any],
        soil_type: str = "Loam",
    ) -> Dict[str, Any]:
        import pandas as pd
        from services.irrigation_engine import IrrigationEngine

        b1, c1 = self._get_model("soil_moisture_root_t1_regressor")
        b3, c3 = self._get_model("soil_moisture_root_t3_regressor")
        if b1 is None or c1 is None:
            inference_monitor.record("soil_moisture_forecast", "soil_moisture_root_t1_regressor", True, ["Artifact unavailable"])
            return {"ml_used": False, "fallback_used": True}

        hub = _nearest_hub(latitude, longitude)
        now = datetime.now(timezone.utc)
        doy = float(now.timetuple().tm_yday)
        t_mean = float(weather_ctx.get("temperature_c") or 29.0)
        rh = float(weather_ctx.get("humidity_percent") or 65.0)
        precip_today = float(weather_ctx.get("precipitation_mm") or 0.0)
        et0 = float(weather_ctx.get("et0_mm") or 4.5)
        wind = float(weather_ctx.get("wind_speed_kmh") or 10.0)
        gusts = float(weather_ctx.get("wind_gusts_kmh") or wind * 1.35)
        vpd = float(weather_ctx.get("vpd_kpa") or max(0.3, 0.61078 * math.exp(17.27 * t_mean / (t_mean + 237.3)) * (1.0 - rh / 100.0)))
        sm0 = float(max(0.05, min(0.55, current_sm_m3)))

        row = {
            "latitude": float(latitude),
            "longitude": float(longitude),
            "doy_sin": math.sin(2.0 * math.pi * doy / 365.25),
            "doy_cos": math.cos(2.0 * math.pi * doy / 365.25),
            "temperature_2m_max": float(weather_ctx.get("temp_max_c") or t_mean + 4.0),
            "temperature_2m_min": float(weather_ctx.get("temp_min_c") or t_mean - 4.0),
            "temperature_2m_mean": t_mean,
            "temp_range_c": float(weather_ctx.get("temp_max_c") or t_mean + 4.0) - float(weather_ctx.get("temp_min_c") or t_mean - 4.0),
            "relative_humidity_2m_mean": rh,
            "precipitation_sum": precip_today,
            "et0_fao_evapotranspiration": et0,
            "wind_speed_10m_max": wind,
            "wind_gusts_10m_max": gusts,
            "shortwave_radiation_sum": float(weather_ctx.get("solar_mj") or 18.5),
            "vapour_pressure_deficit_max": vpd,
            "soil_moisture_0_to_7cm_mean": sm0,
            "soil_moisture_7_to_28cm_mean": sm0,
            "sm_root_lag1": sm0,
            "sm_root_lag3": sm0,
            "sm_root_lag7": sm0,
            "sm_surf_lag1": sm0,
            "rain_3d": float(weather_ctx.get("rain_next_24h_mm") or precip_today),
            "rain_7d": float(weather_ctx.get("rain_next_48h_mm") or precip_today) * 1.5,
            "rain_14d": float(weather_ctx.get("rain_next_48h_mm") or precip_today) * 2.5,
            "et0_3d": et0 * 3.0,
            "et0_7d": et0 * 7.0,
            "water_balance_7d": (float(weather_ctx.get("rain_next_48h_mm") or precip_today) * 1.5) - et0 * 7.0,
            "temp_mean_7d": t_mean,
            "tmax_3d": t_mean + 4.0,
            "vpd_3d": vpd,
            "rh_3d": rh,
            "wind_3d": wind,
            "hub_id": hub["hub_id"],
        }
        ood_flags = check_feature_ood(row, b1.get("training_bounds", {}))
        X = pd.DataFrame([{k: row[k] for k in b1["features"]}])

        pred_t1_m3 = float(np.clip(sm0 + float(b1["estimator"].predict(X)[0]), 0.04, 0.55))
        pred_t3_m3 = float(np.clip(sm0 + float(b3["estimator"].predict(X)[0]), 0.04, 0.55)) if b3 is not None else None

        hyd = IrrigationEngine.get_soil_properties(soil_type)
        wp, fc = hyd["theta_wp"], hyd["theta_fc"]

        def _to_awc_pct(sm: float) -> float:
            return round(max(5.0, min(100.0, ((sm - wp) / max(fc - wp, 0.05)) * 100.0)), 1)

        inference_monitor.record("soil_moisture_forecast", "soil_moisture_root_t1_regressor", False, ood_flags, constraint_adjusted=True)
        return {
            "ml_used": True,
            "fallback_used": False,
            "model_status": c1.get("promotion_status"),
            "t3_status": c3.get("promotion_status") if c3 else "UNAVAILABLE",
            "information_type": "REANALYSIS_MODEL_ESTIMATED",
            "is_in_situ_sensor": False,
            "model_name": "soil_moisture_root_t1_regressor",
            "model_version": c1.get("version"),
            "algorithm": c1.get("algorithm"),
            "current_rootzone_m3_m3": round(sm0, 4),
            "predicted_t1d_rootzone_m3_m3": round(pred_t1_m3, 4),
            "predicted_t3d_rootzone_m3_m3": round(pred_t3_m3, 4) if pred_t3_m3 is not None else None,
            "predicted_t1d_awc_pct": _to_awc_pct(pred_t1_m3),
            "predicted_t3d_awc_pct": _to_awc_pct(pred_t3_m3) if pred_t3_m3 is not None else None,
            "t1_conformal_90_m3": b1.get("conformal_90_halfwidth_m3"),
            "t3_conformal_90_m3": b3.get("conformal_90_halfwidth_m3") if b3 else None,
            "test_r2_t1": c1["test_metrics"]["r2"],
            "test_mae_t1_m3": c1["test_metrics"]["mae"],
            "loho_mean_mae_m3": (c1.get("loho_spatial_summary") or {}).get("mean_ml_mae"),
            "nearest_era5_hub": hub["name"],
            "top_feature_drivers": c1.get("top_feature_drivers", [])[:4],
            "ood_flags": ood_flags,
            "scientific_constraint_applied": True,
        }

    # ------------------------------------------------------------------
    # Engines H, I & K: Weather Risks, Sowing Adequacy & Spray Probabilities
    # ------------------------------------------------------------------
    def predict_agro_weather_risks(
        self,
        latitude: float,
        longitude: float,
        weather_ctx: Dict[str, Any],
    ) -> Dict[str, Any]:
        import pandas as pd

        hub = _nearest_hub(latitude, longitude)
        now = datetime.now(timezone.utc)
        doy = float(now.timetuple().tm_yday)
        t_mean = float(weather_ctx.get("temperature_c") or 29.0)
        rh = float(weather_ctx.get("humidity_percent") or 65.0)
        precip_today = float(weather_ctx.get("precipitation_mm") or 0.0)
        et0 = float(weather_ctx.get("et0_mm") or 4.5)
        wind = float(weather_ctx.get("wind_speed_kmh") or 10.0)
        gusts = float(weather_ctx.get("wind_gusts_kmh") or wind * 1.35)
        vpd = float(weather_ctx.get("vpd_kpa") or max(0.3, 0.61078 * math.exp(17.27 * t_mean / (t_mean + 237.3)) * (1.0 - rh / 100.0)))
        sm0 = float(weather_ctx.get("soil_moisture_rootzone") or 0.25)

        row = {
            "latitude": float(latitude),
            "longitude": float(longitude),
            "doy_sin": math.sin(2.0 * math.pi * doy / 365.25),
            "doy_cos": math.cos(2.0 * math.pi * doy / 365.25),
            "temperature_2m_max": t_mean + 4.0,
            "temperature_2m_min": t_mean - 4.0,
            "temperature_2m_mean": t_mean,
            "temp_range_c": 8.0,
            "relative_humidity_2m_mean": rh,
            "precipitation_sum": precip_today,
            "et0_fao_evapotranspiration": et0,
            "wind_speed_10m_max": wind,
            "wind_gusts_10m_max": gusts,
            "shortwave_radiation_sum": 18.5,
            "vapour_pressure_deficit_max": vpd,
            "soil_moisture_0_to_7cm_mean": sm0,
            "soil_moisture_7_to_28cm_mean": sm0,
            "sm_root_lag1": sm0,
            "sm_root_lag3": sm0,
            "sm_root_lag7": sm0,
            "sm_surf_lag1": sm0,
            "rain_3d": precip_today * 2.0,
            "rain_7d": precip_today * 3.0,
            "rain_14d": precip_today * 5.0,
            "et0_3d": et0 * 3.0,
            "et0_7d": et0 * 7.0,
            "water_balance_7d": (precip_today * 3.0) - et0 * 7.0,
            "temp_mean_7d": t_mean,
            "tmax_3d": t_mean + 4.0,
            "vpd_3d": vpd,
            "rh_3d": rh,
            "wind_3d": wind,
            "hub_id": hub["hub_id"],
        }

        specs = [
            ("heavy_rain_48h_risk", "weather_heavy_rain_48h_classifier"),
            ("heat_stress_48h_risk", "weather_heat_stress_48h_classifier"),
            ("dry_spell_7d_risk", "weather_dry_spell_7d_classifier"),
            ("sowing_14d_moisture_adequacy", "sowing_establishment_classifier"),
            ("next_day_spray_window_suitability", "spray_morning_window_classifier"),
        ]
        risks: Dict[str, Any] = {"ml_used": False, "nearest_era5_hub": hub["name"], "predictions": {}, "downgraded_to_deterministic_nwp": []}
        for key, model_name in specs:
            bundle, card = self._get_model(model_name)
            if bundle is None or card is None:
                status_val = card.get("promotion_status") if card else "UNAVAILABLE"
                risks["downgraded_to_deterministic_nwp"].append(
                    {"risk_key": key, "model_name": model_name, "model_status": status_val, "fallback": "DETERMINISTIC_NWP_AND_SAFETY_GATES"}
                )
                inference_monitor.record(key, model_name, True, [f"Model gated ({status_val})"])
                continue
            X = pd.DataFrame([{k: row[k] for k in bundle["features"]}])
            prob = float(bundle["estimator"].predict_proba(X)[0, 1])
            thr = float(bundle.get("decision_threshold", 0.5))
            risks["ml_used"] = True
            risks["predictions"][key] = {
                "probability": round(prob, 4),
                "flagged": prob >= thr,
                "decision_threshold": thr,
                "model_status": card.get("promotion_status"),
                "model_name": model_name,
                "model_version": card.get("version"),
                "algorithm": card.get("algorithm"),
                "test_roc_auc": card["test_metrics"].get("roc_auc"),
            }
            inference_monitor.record(key, model_name, False, [])
        return risks

    # ------------------------------------------------------------------
    # Engine J: AGMARKNET 7-Day Mandi Price & Direction Forecast
    # ------------------------------------------------------------------
    @staticmethod
    def _map_agmarknet_commodity(commodity: str) -> Optional[str]:
        low = (commodity or "").lower()
        if any(k in low for k in ("rice", "paddy")):
            return "Rice"
        if any(k in low for k in ("maize", "corn")):
            return "Maize"
        if "wheat" in low:
            return "Wheat"
        if "soy" in low:
            return "Soyabean"
        if any(k in low for k in ("black gram", "blackgram", "urad")):
            return "Black Gram Urd Beans"
        if any(k in low for k in ("green gram", "moong")):
            return "Green Gram Moong"
        return None

    def predict_market_7d(
        self,
        commodity: str,
        state: str,
        modal_price_t0: float,
        price_spread_t0: float = 150.0,
        arrivals_t0: float = 20.0,
        trend_pct: float = 0.0,
    ) -> Dict[str, Any]:
        import pandas as pd

        mapped_comm = self._map_agmarknet_commodity(commodity)
        reg_b, reg_c = self._get_model("mandi_price_7d_regressor")
        cls_b, cls_c = self._get_model("mandi_direction_7d_classifier")
        if reg_b is None or reg_c is None or mapped_comm is None or modal_price_t0 <= 0:
            if reg_c is not None and reg_b is None:
                reason = (
                    f"Market ML ({reg_c.get('promotion_status')}) downgraded to deterministic spot/comparable bands; "
                    "2012-2017 AGMARKNET data is historical-only while api.data.gov.in access is blocked."
                )
            elif mapped_comm is None:
                reason = f"Commodity '{commodity}' not in AGMARKNET-trained cohort (Rice, Maize, Wheat, Soyabean, Black Gram, Green Gram)."
            else:
                reason = "Valid spot price or ML artifact missing."
            inference_monitor.record("market_intelligence", "mandi_price_7d_regressor", True, [reason])
            return {
                "ml_used": False,
                "fallback_used": True,
                "model_status": reg_c.get("promotion_status") if reg_c else "UNAVAILABLE",
                "fallback_reason": reason,
            }

        now = datetime.now(timezone.utc)
        doy = float(now.timetuple().tm_yday)
        r_lag = max(-0.20, min(0.20, float(trend_pct) / 100.0))
        row = {
            "month": float(now.month),
            "doy_sin": math.sin(2.0 * math.pi * doy / 365.25),
            "doy_cos": math.cos(2.0 * math.pi * doy / 365.25),
            "modal_price_t0": float(modal_price_t0),
            "price_spread_t0": float(max(0.0, price_spread_t0)),
            "arrivals_t0": float(max(0.0, arrivals_t0)),
            "ret_1obs": r_lag * 0.3,
            "ret_3obs": r_lag * 0.6,
            "ret_7obs": r_lag,
            "roll_mean_14obs": float(modal_price_t0) / (1.0 + 0.5 * r_lag),
            "roll_std_14obs": max(20.0, float(modal_price_t0) * 0.025),
            "roll_arrivals_mean": float(max(1.0, arrivals_t0)),
            "commodity": mapped_comm,
            "state": state or "Tamil Nadu",
        }
        X = pd.DataFrame([{k: row[k] for k in reg_b["features"]}])
        log_ret = float(np.clip(reg_b["estimator"].predict(X)[0], -0.35, 0.35))
        pred_7d = round(float(modal_price_t0) * math.exp(log_ret), 1)
        rel_hw = float(reg_b.get("conformal_90_rel_halfwidth", 0.077))
        low_7d = round(pred_7d * (1.0 - rel_hw), 1)
        high_7d = round(pred_7d * (1.0 + rel_hw), 1)

        dir_label = "STABLE"
        dir_probs = {}
        if cls_b is not None:
            probs = cls_b["estimator"].predict_proba(X)[0]
            labels = cls_b["class_labels"]
            dir_probs = {labels[i]: round(float(probs[i]), 4) for i in range(len(labels))}
            dir_label = labels[int(np.argmax(probs))]

        inference_monitor.record("market_intelligence", "mandi_price_7d_regressor", False, [])
        return {
            "ml_used": True,
            "fallback_used": False,
            "model_name": "mandi_price_7d_regressor",
            "model_version": reg_c.get("version"),
            "algorithm": reg_c.get("algorithm"),
            "mapped_commodity": mapped_comm,
            "predicted_modal_price_7d_inr_qtl": pred_7d,
            "forecast_low_7d": low_7d,
            "forecast_high_7d": high_7d,
            "conformal_90_rel_halfwidth_pct": round(rel_hw * 100.0, 2),
            "predicted_direction_7d": dir_label,
            "direction_probabilities": dir_probs,
            "test_mape_pct": reg_c["test_metrics"].get("mape_pct"),
            "top_feature_drivers": reg_c.get("top_feature_drivers", [])[:4],
            "disclaimer": "Estimate conditioned on spot price & 2012-2017 AGMARKNET dynamics; not a guaranteed mandi price.",
        }

    # ------------------------------------------------------------------
    # Engine C: Sentinel-2 Crop-Weather Anomaly Score
    # ------------------------------------------------------------------
    def score_satellite_anomaly(
        self,
        mean_ndvi: float,
        mean_ndmi: float,
        weather_ctx: Dict[str, Any],
        std_ndvi: float = 0.05,
    ) -> Dict[str, Any]:
        import pandas as pd

        b, c = self._get_model("sentinel2_vegetation_anomaly_detector")
        if b is None or c is None:
            status_val = c.get("promotion_status") if c else "UNAVAILABLE"
            reason = (
                "Sentinel-2 anomaly detector downgraded to research-only without plot stress labels; "
                "using deterministic NDVI vigor tiers."
            )
            inference_monitor.record("crop_health_anomaly", "sentinel2_vegetation_anomaly_detector", True, [f"Gated ({status_val})"])
            return {"ml_used": False, "fallback_used": True, "model_status": status_val, "fallback_reason": reason}
        row = {
            "mean_ndvi": float(mean_ndvi),
            "mean_ndmi": float(mean_ndmi),
            "std_ndvi": float(std_ndvi),
            "era5_rain_14d": float(weather_ctx.get("rain_next_48h_mm") or 10.0) * 2.0,
            "era5_et0_14d": float(weather_ctx.get("et0_mm") or 4.5) * 14.0,
            "era5_temp_mean_14d": float(weather_ctx.get("temperature_c") or 29.0),
            "era5_sm_root_mean_14d": float(weather_ctx.get("soil_moisture_rootzone") or 0.28),
        }
        X = pd.DataFrame([{k: row[k] for k in b["features"]}])
        pred = int(b["estimator"].predict(X)[0])
        score = float(b["estimator"].decision_function(X)[0])
        inference_monitor.record("crop_health_anomaly", "sentinel2_vegetation_anomaly_detector", False, [])
        return {
            "ml_used": True,
            "model_name": "sentinel2_vegetation_anomaly_detector",
            "model_version": c.get("version"),
            "algorithm": c.get("algorithm"),
            "is_anomaly": pred == -1,
            "anomaly_score": round(score, 4),
            "status_label": "ANOMALOUS_VEG_WEATHER_STATE" if pred == -1 else "WITHIN_NORMAL_ENVELOPE",
        }


ml_inference_service = MLInferenceService()
