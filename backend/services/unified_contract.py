"""
Task 7: Unified Engine Response Contract for GeoPulse ML v2.0.0.

Every farmer-facing agricultural intelligence engine (Soil Moisture, Weather,
Spray, Irrigation, Fertilizer, Sowing, Market, Satellite, Yield, Disease Risk,
Crop Suitability) emits a standardized `contract` payload matching this exact schema.

Design guarantees:
- Strict `result_type` taxonomy:
    OBSERVED | ML_PREDICTED | REANALYSIS_ESTIMATED |
    SCIENTIFICALLY_CALCULATED | HISTORICAL_ESTIMATE | RULE_BASED
- Never coerces missing sensor/pixel/measurement values (`None`) into `0`.
- Never emits misleading uncalibrated percentage confidence scores.
- Always states `model_name` & `model_version` when ML is actually used,
  and sets both to `None` when rule-based, historical, or scientific fallback executes.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, Optional


class ContractResultType(str, Enum):
    OBSERVED = "OBSERVED"
    ML_PREDICTED = "ML_PREDICTED"
    REANALYSIS_ESTIMATED = "REANALYSIS_ESTIMATED"
    SCIENTIFICALLY_CALCULATED = "SCIENTIFICALLY_CALCULATED"
    HISTORICAL_ESTIMATE = "HISTORICAL_ESTIMATE"
    RULE_BASED = "RULE_BASED"


def map_info_type_to_result_type(info_type: Optional[str], ml_used: bool = False, source: str = "") -> ContractResultType:
    """Translate internal provenance / fallback tiers to the strict Task 7 contract enum."""
    raw = (info_type or "").upper()
    src_low = (source or "").lower()
    if raw in ("MEASURED", "OBSERVED", "MEASURED_FROM_DOWNLOADED_PIXELS", "USER_REPORTED"):
        return ContractResultType.OBSERVED
    if raw == "HISTORICAL" or "archive" in src_low or "historical" in src_low or "wfp" in src_low:
        return ContractResultType.HISTORICAL_ESTIMATE
    if raw == "RULE_BASED_SCREENING" or "rule" in src_low or "icar" in src_low or "tnau" in src_low or "stull" in src_low:
        if "era5" in src_low or "reanalysis" in src_low:
            return ContractResultType.REANALYSIS_ESTIMATED
        return ContractResultType.RULE_BASED if raw == "RULE_BASED_SCREENING" else ContractResultType.SCIENTIFICALLY_CALCULATED
    if "era5" in src_low or "reanalysis" in src_low or "nasa power" in src_low:
        return ContractResultType.REANALYSIS_ESTIMATED
    if ml_used and raw in ("MODEL_ESTIMATED", "PROVIDER_FORECAST"):
        return ContractResultType.ML_PREDICTED
    if raw == "PROVIDER_FORECAST":
        return ContractResultType.REANALYSIS_ESTIMATED
    if raw in ("AI_INFERRED", "MODEL_ESTIMATED"):
        return ContractResultType.SCIENTIFICALLY_CALCULATED
    return ContractResultType.RULE_BASED


def build_unified_contract(
    *,
    result: Any,
    result_type: ContractResultType | str,
    data_source: str,
    observation_date: Optional[str],
    prediction_horizon: str,
    geographic_resolution: str,
    model_name: Optional[str] = None,
    model_version: Optional[str] = None,
    confidence_level: Optional[str] = None,
    uncertainty_note: Optional[str] = None,
    uncertainty_bounds: Optional[Dict[str, Any]] = None,
    fallback_used: bool = False,
    fallback_reason: Optional[str] = None,
    limitations: str,
    actionable_advisory: str,
) -> Dict[str, Any]:
    """
    Construct the canonical Task 7 contract dict.

    Preserves `None` when a measurement does not exist and excludes arbitrary percentage confidence claims.
    """
    rt_val = result_type.value if isinstance(result_type, ContractResultType) else str(result_type)
    if rt_val not in {e.value for e in ContractResultType}:
        rt_val = ContractResultType.RULE_BASED.value

    lvl = (confidence_level or "LOW").upper().strip()
    if lvl not in ("HIGH", "MODERATE", "LOW", "VERY_LOW"):
        lvl = "MODERATE" if "MODERATE" in lvl else ("HIGH" if "HIGH" in lvl else "LOW")

    uncertainty_obj: Dict[str, Any] = {
        "confidence_level": lvl,
        "summary": uncertainty_note or f"Evidence-tier confidence: {lvl.replace('_', ' ').title()}",
    }
    if uncertainty_bounds:
        uncertainty_obj["bounds"] = uncertainty_bounds

    return {
        "result": result,
        "result_type": rt_val,
        "data_source": data_source,
        "observation_date": observation_date,
        "prediction_horizon": prediction_horizon,
        "geographic_resolution": geographic_resolution,
        "model_name": model_name,
        "model_version": model_version,
        "uncertainty": uncertainty_obj,
        "fallback_used": bool(fallback_used),
        "fallback_reason": fallback_reason if fallback_used else None,
        "limitations": limitations,
        "actionable_advisory": actionable_advisory,
    }
