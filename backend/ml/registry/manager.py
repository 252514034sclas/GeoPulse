"""
Model artifact versioning, JSON Model Card registry, promotion status checks,
and prediction monitoring / input drift summaries.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib

from ml.config import MODELS_DIR, REGISTRY_DIR


def save_model_artifact(
    model_name: str,
    version: str,
    estimator: Any,
    model_card: Dict[str, Any],
) -> Tuple[Path, Path]:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    REGISTRY_DIR.mkdir(parents=True, exist_ok=True)
    artifact_path = MODELS_DIR / f"{model_name}__{version}.joblib"
    joblib.dump(estimator, artifact_path)

    card = dict(model_card)
    card["model_name"] = model_name
    card["version"] = version
    card["artifact_path"] = str(artifact_path.relative_to(MODELS_DIR.parent.parent)).replace("\\", "/")
    card["saved_at_utc"] = datetime.now(timezone.utc).isoformat()
    card_path = REGISTRY_DIR / f"{model_name}.json"
    card_path.write_text(json.dumps(card, indent=2), encoding="utf-8")
    return artifact_path, card_path


def load_model_card(model_name: str) -> Optional[Dict[str, Any]]:
    p = REGISTRY_DIR / f"{model_name}.json"
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def list_all_model_cards() -> List[Dict[str, Any]]:
    if not REGISTRY_DIR.exists():
        return []
    cards = []
    for p in sorted(REGISTRY_DIR.glob("*.json")):
        if p.name == "training_summary.json":
            continue
        try:
            cards.append(json.loads(p.read_text(encoding="utf-8")))
        except Exception:
            continue
    return cards


APPROVED_PROMOTION_STATUSES = {
    "APPROVED_PRODUCTION",
    "APPROVED_PRODUCTION_REGIONAL_ENVELOPE",
    "APPROVED_PRODUCTION_DISTRICT_BENCHMARK",
    "APPROVED_PRODUCTION_REANALYSIS",
    "APPROVED_PRODUCTION_MONTHLY_RETAIL",
}


def load_registered_estimator(model_name: str) -> Tuple[Optional[Any], Optional[Dict[str, Any]]]:
    card = load_model_card(model_name)
    if not card or card.get("promotion_status") not in APPROVED_PROMOTION_STATUSES:
        return None, card
    rel = card.get("artifact_path")
    if not rel:
        return None, card
    art_path = MODELS_DIR.parent.parent / rel
    if not art_path.exists():
        art_path = MODELS_DIR / f"{model_name}__{card.get('version')}.joblib"
    if not art_path.exists():
        return None, card
    return joblib.load(art_path), card
