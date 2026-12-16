"""Shared Pytest configuration and isolated test fixtures for GeoPulse API QA."""
from __future__ import annotations

import os
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Dict, Generator

import pytest

_BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

_TMP_DB_DIR = tempfile.mkdtemp(prefix="geopulse_pytest_")
_TMP_DB_PATH = Path(_TMP_DB_DIR) / "geopulse_qa_pytest.db"

os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DB_PATH.as_posix()}"
os.environ.setdefault("SECRET_KEY", "geopulse-pytest-qa-signing-secret-2026-only")
os.environ["INTERNAL_API_TOKEN"] = "geopulse-pytest-internal-token-2026"
os.environ["ADMIN_API_TOKEN"] = "geopulse-pytest-admin-token-2026"

from fastapi.testclient import TestClient  # noqa: E402
from main import app  # noqa: E402
from services.rate_limiter import rate_limiter  # noqa: E402


@pytest.fixture(autouse=True)
def reset_rate_limiter_state() -> Generator[None, None, None]:
    """Keep individual Pytest cases isolated from shared IP rate-limit windows."""
    rate_limiter._requests.clear()
    yield
    rate_limiter._requests.clear()


@pytest.fixture(scope="session")
def client() -> Generator[TestClient, None, None]:
    """Session-scoped TestClient backed by an isolated temporary SQLite database."""
    with TestClient(app) as tc:
        yield tc


@pytest.fixture()
def farmer_factory(client: TestClient):
    """Create a fresh authenticated farmer user and return credentials, headers, and user dict."""
    def _create(full_name: str = "QA Farmer", farm_name: str = "Thanjavur QA Farm", lang: str = "en") -> Dict:
        email = f"qa_{uuid.uuid4().hex[:10]}@geopulse.test"
        password = "GeoPulseQa!2026"
        res = client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "full_name": full_name,
                "password": password,
                "farm_name": farm_name,
                "preferred_language": lang,
            },
        )
        assert res.status_code == 200, res.text
        data = res.json()
        return {
            "email": email,
            "password": password,
            "token": data["access_token"],
            "headers": {"Authorization": f"Bearer {data['access_token']}"},
            "user": data["user"],
        }

    return _create


@pytest.fixture()
def agri_validation_stub(monkeypatch: pytest.MonkeyPatch):
    """Stub external GIS providers to deterministic agricultural approval for isolated CRUD tests."""
    from services.land_validation_service import LandValidationService

    def _fake_validate(**kwargs):
        return {
            "status": "AGRICULTURAL",
            "is_agricultural_valid": True,
            "can_register": True,
            "confidence_level": "HIGH",
            "suitability_score": 0.94,
            "area_m2": 10000.0,
            "area_acres": 2.47,
            "centroid_lat": float(kwargs.get("latitude") or 10.8155),
            "centroid_lon": float(kwargs.get("longitude") or 79.1645),
            "building_count": 0,
            "minor_farm_structures_count": 0,
            "building_coverage_pct": 0.0,
            "built_up_pct": 0.0,
            "cropland_pct": 94.0,
            "vegetation_pct": 96.0,
            "water_pct": 0.0,
            "mean_ndvi": 0.68,
            "mean_ndbi": -0.25,
            "cloud_cover_pct": 4.0,
            "title": "Verified Agricultural Land",
            "farmer_message": "This parcel matches agricultural farmland.",
            "farmer_message_ta": "இது விவசாய நிலம்.",
            "recommended_action": "Continue saving this field.",
            "recommended_action_ta": "வயலை சேமிக்கலாம்.",
            "reasons": ["10m land cover shows 94.0% cropland and 0.0% built-up surface."],
            "data_sources_used": ["ESA WorldCover 10m (2.0.0)", "Copernicus Sentinel-2 L2A"],
            "missing_or_unavailable_sources": [],
            "image_acquisition_date": "2026-11-30",
            "land_cover_source": "ESA WorldCover 10m (2.0.0)",
            "building_footprint_source": "OpenStreetMap Overpass",
            "building_footprint_date": "2026-12-01",
            "limitations": [],
            "validated_at": "2026-12-15T00:00:00Z",
            "retry_recommended": False,
        }

    monkeypatch.setattr(LandValidationService, "validate_parcel", staticmethod(_fake_validate))
    return _fake_validate
