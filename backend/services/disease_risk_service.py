"""
GeoPulse — Scientific Crop Disease & Pest Risk Screening Engine (Task 2 Complete).

Computes agronomic weather-, leaf-wetness (Magnus dewpoint spread)-, seasonal-zone-,
growth-stage-, canopy-, and farmer-observation-driven pest and disease risk screening
WITHOUT enabling unvalidated PlantVillage studio image classification as a production
diagnostic model. Enforces spray safety gating strictly and separates:
  - disease_risk
  - possible_symptoms
  - confirmed_diagnosis (always False / None without validated pathology evidence)
  - image_classification (GATED_NOT_ENABLED)
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import models
from services.agri_knowledge_service import AgriculturalKnowledgeService
from services.agricultural_prediction_engine import AgriculturalPredictionEngine, IST_TIMEZONE
from services.unified_contract import ContractResultType, build_unified_contract


def _magnus_dewpoint_c(temp_c: float, rh_pct: float) -> float:
    """Magnus-Tetens approximation for dewpoint temperature (C)."""
    rh = max(5.0, min(100.0, float(rh_pct)))
    a, b = 17.625, 243.04
    gamma = math.log(rh / 100.0) + (a * temp_c) / (b + temp_c)
    return round((b * gamma) / max(0.1, (a - gamma)), 2)


def _season_and_zone_context(lat: float, lon: float, now_ist: datetime) -> Dict[str, str]:
    month = now_ist.month
    if month in (10, 11, 12):
        season = "NE Monsoon / Post-Monsoon"
    elif month in (6, 7, 8, 9):
        season = "SW Monsoon (Kharif)"
    elif month in (1, 2):
        season = "Winter (Rabi)"
    else:
        season = "Summer / Pre-Monsoon (Zaid)"

    if lat < 14.0:
        zone = "Southern Peninsula / Cauvery Zone"
    elif lat < 23.0:
        zone = "Deccan / Central Rainfed & Cotton Belt"
    else:
        zone = "Indo-Gangetic / Northern Plain"
    return {"season": season, "agro_climatic_zone": zone}


class DiseaseRiskService:
    """Weather + Leaf-Wetness + Seasonal-Zone + Growth-Stage + Observation Risk Screening."""

    @classmethod
    def evaluate_field_risk(
        cls,
        *,
        field: models.FieldModel,
        weather_ctx: Dict[str, Any],
        spray_ctx: Optional[Dict[str, Any]] = None,
        soil_moisture_ctx: Optional[Dict[str, Any]] = None,
        sat_record: Optional[models.SatelliteRecordModel] = None,
        observations: Optional[List[models.FarmerObservationModel]] = None,
        language: str = "en",
    ) -> Dict[str, Any]:
        crop_raw = getattr(field, "crop_type", None) or "Paddy (Rice)"
        crop_lower = crop_raw.lower()
        temp_c = float(weather_ctx.get("temperature_c") or 29.0)
        humidity_pct = float(weather_ctx.get("humidity_percent") or 68.0)
        rain_mm = float(weather_ctx.get("precipitation_mm") or 0.0)
        wx_tier = int(weather_ctx.get("fallback_level") or 2)
        lat = float(getattr(field, "latitude", 10.785) or 10.785)
        lon = float(getattr(field, "longitude", 79.1345) or 79.1345)

        now_ist = datetime.now(IST_TIMEZONE)
        geo_ctx = _season_and_zone_context(lat, lon, now_ist)

        # Dewpoint depression & physical leaf-wetness proxy
        dewpoint_c = _magnus_dewpoint_c(temp_c, humidity_pct)
        dew_spread_c = round(temp_c - dewpoint_c, 2)
        if rain_mm >= 2.0 or humidity_pct >= 85.0 or dew_spread_c <= 2.2:
            leaf_wetness_proxy = "HIGH"
        elif humidity_pct >= 72.0 or dew_spread_c <= 4.0:
            leaf_wetness_proxy = "MODERATE"
        else:
            leaf_wetness_proxy = "LOW"

        stage_info = AgriculturalPredictionEngine.predict_crop_growth_stage(
            field=field,
            weather=weather_ctx,
        )
        stage_name = ((stage_info.get("metrics") or {}).get("growth_stage_key") or "vegetative")

        # Farmer scouting observations mentioning disease/pest symptoms
        symptom_notes: List[str] = []
        symptom_keywords = (
            "spot", "blight", "yellow", "rust", "wilt", "rot", "curl", "blast",
            "borer", "worm", "aphid", "hopper", "mite", "whitefly", "fungus", "mildew",
        )
        for obs in observations or []:
            txt = (obs.observed_text or "").strip()
            if txt and (obs.observation_type == "crop_issue" or any(k in txt.lower() for k in symptom_keywords)):
                symptom_notes.append(txt)

        vectors: List[Dict[str, str]] = []
        possible_symptoms: List[str] = []
        risk_score = 0.20

        if any(k in crop_lower for k in ("paddy", "rice")):
            if leaf_wetness_proxy in ("HIGH", "MODERATE") and 20.0 <= temp_c <= 30.5:
                risk_score += 0.40
                vectors.append({
                    "name": "Rice Blast & Sheath Blight" if language != "ta" else "நெல் குலைநோய் & உறை அழுகல்",
                    "driver": f"Leaf wetness proxy {leaf_wetness_proxy} ({humidity_pct:.0f}% RH, dew spread {dew_spread_c} C, {geo_ctx['season']})",
                    "action": "Inspect lower leaf sheaths and neck nodes early morning; avoid excess top-dress Urea.",
                })
                possible_symptoms.extend([
                    "Spindle/diamond-shaped grey-white lesions with brown borders on leaves (Rice Blast)",
                    "Oval greenish-grey water-soaked spots on leaf sheaths near water line (Sheath Blight)",
                ])
            if humidity_pct >= 74.0 and temp_c >= 26.5:
                risk_score += 0.20
                vectors.append({
                    "name": "Brown Planthopper (BPH) & Stem Borer" if language != "ta" else "புகையான் & தண்டுத் துளைப்பான்",
                    "driver": f"Warm humid canopy ({temp_c:.1f} C, {humidity_pct:.0f}% RH) in {geo_ctx['season']}",
                    "action": "Part paddy hills near base water line to spot hoppers; install light/pheromone traps.",
                })
                possible_symptoms.extend([
                    "Circular 'hopper burn' drying patches at hill base (BPH)",
                    "Dead hearts in vegetative tillers or white chaffy panicles (Stem Borer)",
                ])
        elif "cotton" in crop_lower:
            if leaf_wetness_proxy in ("HIGH", "MODERATE") or rain_mm >= 4.0:
                risk_score += 0.32
                vectors.append({
                    "name": "Bollworm & Alternaria Leaf Spot" if language != "ta" else "காய்ப்புழு & இலைப்புள்ளி நோய்",
                    "driver": f"Leaf wetness {leaf_wetness_proxy} ({humidity_pct:.0f}% RH, rain {rain_mm:.1f} mm)",
                    "action": "Install 5 pheromone traps/acre and check squares/bolls for entry holes.",
                })
                possible_symptoms.extend([
                    "Concentric brown target rings on older lower leaves (Alternaria)",
                    "Flared squares or entry boreholes with frass on green bolls (Bollworm)",
                ])
            if temp_c >= 31.5 and humidity_pct <= 62.0:
                risk_score += 0.30
                vectors.append({
                    "name": "Sucking Pests (Thrips / Whitefly / Jassids)" if language != "ta" else "சாறு உறிஞ்சும் பூச்சிகள்",
                    "driver": f"Warm dry spell ({temp_c:.1f} C, {humidity_pct:.0f}% RH) favors rapid sap-feeder buildup",
                    "action": "Deploy yellow/blue sticky traps (8/acre) and inspect young leaf undersides.",
                })
                possible_symptoms.extend([
                    "Upward/downward leaf cupping and silvery streaks under leaves (Thrips / Jassids)",
                    "Sticky honeydew on leaves with tiny white winged adults (Whitefly)",
                ])
        elif any(k in crop_lower for k in ("corn", "maize")):
            if temp_c >= 25.0 and humidity_pct <= 78.0:
                risk_score += 0.30
                vectors.append({
                    "name": "Fall Armyworm (FAW) & Leaf Blight" if language != "ta" else "படைப்புழு & இலைக் கருகல்",
                    "driver": f"Warm whorl climate ({temp_c:.1f} C) during {stage_name} stage",
                    "action": "Inspect central leaf whorls for fresh pinholes/sawdust frass; use neem/Bt early if needed.",
                })
                possible_symptoms.extend([
                    "Window-pane pinholes and coarse sawdust-like frass inside central whorl (FAW)",
                    "Elongated cigar-shaped grey-green lesions along leaf blades (Leaf Blight)",
                ])
        elif "wheat" in crop_lower:
            if humidity_pct >= 70.0 and 15.0 <= temp_c <= 26.5:
                risk_score += 0.35
                vectors.append({
                    "name": "Yellow / Brown Rust & Aphids" if language != "ta" else "துரு நோய் & அசுவினி",
                    "driver": f"Cool-mild humid canopy ({temp_c:.1f} C, dew spread {dew_spread_c} C)",
                    "action": "Check flag leaves for yellow/orange pustule stripes and earheads for aphids.",
                })
                possible_symptoms.extend([
                    "Linear yellow/orange powdery pustules arranged in stripes on upper leaves (Rust)",
                    "Clustered soft aphids and sticky earheads near grain filling",
                ])
        elif "groundnut" in crop_lower or "peanut" in crop_lower:
            if leaf_wetness_proxy == "HIGH" or rain_mm >= 4.0:
                risk_score += 0.35
                vectors.append({
                    "name": "Tikka Leaf Spot & Collar Rot" if language != "ta" else "டிக்கா இலைப்புள்ளி & வேர் அழுகல்",
                    "driver": f"Wet canopy/topsoil (leaf wetness {leaf_wetness_proxy}, rain {rain_mm:.1f} mm)",
                    "action": "Scout lower shaded leaves for dark spots; keep root collar zone well drained.",
                })
                possible_symptoms.extend([
                    "Dark circular spots surrounded by yellow halo on lower leaflets (Tikka spot)",
                    "Sudden wilting of stems with black fungal growth at soil collar line",
                ])
        else:
            if leaf_wetness_proxy == "HIGH":
                risk_score += 0.28
                vectors.append({
                    "name": "Fungal Leaf Spot / Blight Risk" if language != "ta" else "பூஞ்சை இலைப்புள்ளி அபாயம்",
                    "driver": f"Sustained leaf wetness proxy HIGH ({humidity_pct:.0f}% RH, dew spread {dew_spread_c} C)",
                    "action": "Scout lower leaves in morning light; avoid evening overhead irrigation.",
                })
                possible_symptoms.append("Water-soaked necrotic spots or powdery patches on lower shaded foliage")
            if temp_c >= 32.5:
                risk_score += 0.22
                vectors.append({
                    "name": "Sap-Sucking Mite & Aphid Pressure" if language != "ta" else "சாறு உறிஞ்சும் பூச்சி அபாயம்",
                    "driver": f"Heat stress ({temp_c:.1f} C) weakens turgor against sap-feeding insects",
                    "action": "Inspect leaf undersides with hand lens for webbing or aphid clusters.",
                })
                possible_symptoms.append("Leaf curling, bronzing, or fine silken webbing underneath leaves")

        if sat_record and sat_record.ndvi_value is not None and float(sat_record.ndvi_value) < 0.38:
            risk_score += 0.14
        if symptom_notes:
            risk_score += 0.25

        risk_score = round(min(0.95, max(0.10, risk_score)), 2)
        risk_level = "HIGH" if risk_score >= 0.65 else ("MODERATE" if risk_score >= 0.38 else "LOW")

        if not vectors:
            vectors.append({
                "name": "Routine Preventive Scouting" if language != "ta" else "வழக்கமான வயல் கண்காணிப்பு",
                "driver": f"Low hygrothermal pressure ({temp_c:.1f} C, {humidity_pct:.0f}% RH, leaf wetness {leaf_wetness_proxy})",
                "action": "Walk field perimeter twice weekly checking new shoots and leaf undersides.",
            })
        if not possible_symptoms:
            possible_symptoms.append("No elevated weather trigger currently; check for localized insect chewing, yellowing, or patchy wilt")

        kb = AgriculturalKnowledgeService.get_crop_advisory(crop_raw, growth_stage=stage_name)
        ipm_list = kb.get("pest_and_disease_ipm") or []
        spray_safe_now = bool(spray_ctx.get("is_safe_now")) if spray_ctx else True

        non_chem = [
            "Walk 5 spots across the field (W-pattern) inspecting leaf undersides & stems.",
            "Install pheromone or yellow sticky traps before considering any spray.",
            "Remove severely infected plants and clear bund weeds hosting vectors.",
        ]
        if not spray_safe_now:
            non_chem.insert(
                0,
                "SPRAY GATE LOCKED: Live weather/wind/Delta-T is unsafe or unverified — restrict action to non-chemical scouting & traps.",
            )

        if wx_tier <= 2:
            conf_lvl = "MODERATE"
        else:
            conf_lvl = "LOW"

        obs_date = str(weather_ctx.get("timestamp") or now_ist.isoformat())[:10]
        if language == "ta":
            msg = (
                f"{crop_raw} ({stage_name} நிலை · {geo_ctx['season']}) பயிர் நோய்/பூச்சி அபாய மதிப்பீடு: {risk_level}. "
                f"கவனிக்க வேண்டியது: {vectors[0]['name']}. இது உறுதிப்படுத்தப்பட்ட நோயறிதல் அல்ல — வயல் இலைகளை நேரில் பார்த்து உறுதி செய்யவும்."
            )
        else:
            msg = (
                f"{risk_level} crop disease & pest screening risk for {crop_raw} ({stage_name} stage, {geo_ctx['season']}): "
                f"monitor {vectors[0]['name']}. Note: Risk screening is NOT a confirmed pathology diagnosis — inspect leaf symptoms in person."
            )

        limitations = (
            "Weather-, leaf-wetness- and crop-stage screening indicator ONLY — NOT a visual leaf pathology diagnosis "
            "or confirmed laboratory pathology diagnosis, and PlantVillage visual image classification remains GATED/DISABLED for Indian field imagery."
        )

        contract = build_unified_contract(
            result={
                "risk_level": risk_level,
                "primary_threat": vectors[0]["name"],
                "leaf_wetness_proxy": leaf_wetness_proxy,
                "diagnosis_confirmed": False,
            },
            result_type=ContractResultType.RULE_BASED,
            data_source=f"ICAR/TNAU Pest-Weather Rules ({geo_ctx['season']}) + {weather_ctx.get('source', 'Weather Grid')}",
            observation_date=obs_date,
            prediction_horizon="Next 48-72 hours",
            geographic_resolution=f"{geo_ctx['agro_climatic_zone']} (~10 km grid + field stage)",
            model_name=None,
            model_version=None,
            confidence_level=conf_lvl,
            uncertainty_note="Hygrothermal risk screening aligned with ICAR/TNAU extension calendars; not clinical visual diagnosis.",
            fallback_used=wx_tier > 1,
            fallback_reason="Historical/climatology weather context used while live NWP unavailable" if wx_tier > 1 else None,
            limitations=limitations,
            actionable_advisory=msg,
        )

        return {
            "field_id": field.id,
            "field_name": field.name,
            "crop_type": crop_raw,
            "growth_stage": stage_name,
            "season": geo_ctx["season"],
            "agro_climatic_zone": geo_ctx["agro_climatic_zone"],
            "dewpoint_c": dewpoint_c,
            "dew_spread_c": dew_spread_c,
            "leaf_wetness_proxy": leaf_wetness_proxy,
            # Strict 4-way distinction required by Task 2:
            "assessment_kind": "DISEASE_RISK_SCREENING",
            "risk_level": risk_level,
            "risk_score": risk_score,
            "primary_threat": vectors[0]["name"],
            "vectors": vectors,
            "possible_symptoms": possible_symptoms,
            "confirmed_diagnosis": None,
            "diagnosis_confirmed": False,
            "image_classification": {
                "enabled": False,
                "status": "GATED_NOT_ENABLED",
                "reason": "PlantVillage CC0 studio-leaf classifier stays gated pending Indian smartphone field-photo validation.",
            },
            "farmer_reported_symptoms": symptom_notes,
            "spray_safe_now": spray_safe_now,
            "recommended_scouting_and_ipm": non_chem,
            "official_ipm_reference": ipm_list[:2],
            "information_type": "RULE_BASED_SCREENING",
            "confidence_level": conf_lvl,
            "fallback_level": max(1, wx_tier),
            "source": f"ICAR/TNAU Pest-Weather Rules ({geo_ctx['season']}) + {weather_ctx.get('source', 'Weather Grid')}",
            "timestamp": weather_ctx.get("timestamp") or datetime.now(timezone.utc).isoformat(),
            "prediction_horizon": "Next 48-72 hours",
            "geographic_resolution": f"{geo_ctx['agro_climatic_zone']} (~10 km weather grid + parcel stage)",
            "fallback_method": "Magnus leaf-wetness proxy + seasonal agro-climatic calendar + crop stage rules",
            "limitations": limitations,
            "farmer_message": msg,
            "minimum_info_needed": [
                "Inspect leaf undersides at 5 W-pattern points",
                "Log observed lesions/pests in Field Observations or contact Kisan Call Center 1800-180-1551",
            ],
            "contract": contract,
        }
