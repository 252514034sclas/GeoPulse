import os
import time
import logging
from datetime import timedelta
from typing import Dict, Any, Optional, List
import httpx
from time_utils import utc_now_naive

logger = logging.getLogger("geopulse.copernicus")

COPERNICUS_CDSE_TOKEN_URL = "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
COPERNICUS_STAC_URL = os.getenv("COPERNICUS_STAC_URL", "https://catalogue.dataspace.copernicus.eu/stac/search")
PLANETARY_COMPUTER_STAC_URL = os.getenv("PLANETARY_COMPUTER_STAC_URL", "https://planetarycomputer.microsoft.com/api/stac/v1")

class CopernicusSentinelAdapter:
    """
    Adapter for European Space Agency (ESA) Copernicus Data Space Ecosystem (CDSE).
    Portal: https://dataspace.copernicus.eu/
    Documentation: https://documentation.dataspace.copernicus.eu/

    Products:
    - Sentinel-2 Level-2A (Surface Reflectance / Bottom of Atmosphere)
    - Bands:
        * B02: Blue (490 nm, 10m resolution)
        * B04: Red (665 nm, 10m resolution)
        * B08: Near Infrared NIR (842 nm, 10m resolution)
        * B11: Shortwave Infrared SWIR (1610 nm, 20m resolution)
        * SCL: Scene Classification Layer (Cloud, shadow, vegetation mask)
    """

    def __init__(self):
        self.client_id = os.getenv("COPERNICUS_CLIENT_ID") or os.getenv("COPERNICUS_CDSE_CLIENT_ID") or ""
        self.client_secret = os.getenv("COPERNICUS_CLIENT_SECRET") or os.getenv("COPERNICUS_CDSE_CLIENT_SECRET") or ""
        self._access_token: Optional[str] = None
        self._token_expires_at: float = 0.0

    @property
    def is_configured(self) -> bool:
        """Check if CDSE client credentials exist in backend/.env."""
        return bool(self.client_id.strip() and self.client_secret.strip())

    def authenticate(self) -> Optional[str]:
        """
        Authenticate against Copernicus Data Space Ecosystem OAuth2 endpoint.
        Returns Bearer access token if credentials configured.
        """
        if not self.is_configured:
            return None

        now = time.time()
        if self._access_token and now < (self._token_expires_at - 60):
            return self._access_token

        payload = {
            "grant_type": "client_credentials",
            "client_id": self.client_id,
            "client_secret": self.client_secret
        }

        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.post(COPERNICUS_CDSE_TOKEN_URL, data=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    self._access_token = data.get("access_token")
                    expires_in = int(data.get("expires_in", 3600))
                    self._token_expires_at = now + expires_in
                    logger.info("Successfully authenticated with Copernicus Data Space Ecosystem (CDSE).")
                    return self._access_token
        except Exception as e:
            logger.warning(f"Copernicus CDSE OAuth authentication error: {str(e)}")

        return None

    def query_latest_scene(
        self,
        min_lon: float,
        min_lat: float,
        max_lon: float,
        max_lat: float,
        max_cloud_cover: float = 25.0,
        field_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Query the most recent, low-cloud Sentinel-2 Level-2A observation
        for the field boundary bounding box via CDSE or Planetary Computer STAC.
        """
        # 0. Prefer a fresh, field-specific verified raster measurement when field_id is supplied.
        center_lat = (min_lat + max_lat) / 2.0
        center_lon = (min_lon + max_lon) / 2.0
        cached_measured = self._load_verified_field_cache(field_id, center_lat, center_lon)
        if cached_measured is not None:
            return cached_measured

        now = utc_now_naive()
        start_date = (now - timedelta(days=60)).strftime("%Y-%m-%d")
        end_date = now.strftime("%Y-%m-%d")

        search_payload = {
            "collections": ["sentinel-2-l2a"],
            "bbox": [min_lon, min_lat, max_lon, max_lat],
            "datetime": f"{start_date}/{end_date}",
            "query": {
                "eo:cloud_cover": {"lt": max_cloud_cover}
            },
            "sortby": [{"field": "datetime", "direction": "desc"}],
            "limit": 1
        }

        # 1. Try Microsoft Planetary Computer STAC (Free open access with SAS token)
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.post(f"{PLANETARY_COMPUTER_STAC_URL}/search", json=search_payload)
                if resp.status_code == 200:
                    data = resp.json()
                    features = data.get("features", [])
                    if features:
                        feature = features[0]
                        props = feature.get("properties", {})
                        assets = feature.get("assets", {})

                        b2_href = assets.get("B02", {}).get("href")
                        b4_href = assets.get("B04", {}).get("href")
                        b8_href = assets.get("B08", {}).get("href")
                        b11_href = assets.get("B11", {}).get("href")
                        cloud_cover = props.get("eo:cloud_cover")
                        acq_time = props.get("datetime")

                        # Fetch SAS signing token
                        sas_token = ""
                        try:
                            sas_resp = client.get(
                                "https://planetarycomputer.microsoft.com/api/sas/v1/token/sentinel2l2a01/sentinel2-l2",
                                timeout=4.0
                            )
                            if sas_resp.status_code == 200:
                                sas_token = sas_resp.json().get("token", "")
                        except Exception:
                            pass

                        sign_url = lambda u: f"{u}?{sas_token}" if u and sas_token else u

                        # Scene metadata from the STAC catalog is real, but NDVI/NDMI
                        # cannot be derived without downloading and processing the actual
                        # raster bands. Return METADATA_ONLY with null indices rather than
                        # fabricating vegetation measurements from constants.
                        return {
                            "status": "METADATA_ONLY",
                            "data_type": "METADATA_ONLY",
                            "provider": "Copernicus Sentinel-2 Level-2A (ESA)",
                            "processing_provider": "Microsoft Planetary Computer STAC (hosting ESA Copernicus Sentinel-2 Level-2A COGs)",
                            "satellite": "Sentinel-2A / Sentinel-2B / Sentinel-2C",
                            "sensor": "MSI (MultiSpectral Instrument)",
                            "scene_id": feature.get("id"),
                            "acquisition_time": acq_time,
                            "processing_timestamp": utc_now_naive().isoformat() + "Z",
                            "raster_extraction_mode": "STAC_SCENE_CATALOG_METADATA_ONLY",
                            "spatial_resolution_meters": 10.0,
                            "cloud_cover_pct": round(cloud_cover, 2) if cloud_cover is not None else None,
                            "cloud_cover_source": "STAC_PROPERTY" if cloud_cover is not None else "NOT_PROVIDED",
                            "cloud_mask_applied": False,
                            "crop_health_index": None,
                            "crop_health_pct": None,
                            "crop_water_status_index": None,
                            "crop_water_status_rating": None,
                            "bands_available": ["B02_Blue", "B04_Red", "B08_NIR", "B11_SWIR"],
                            "b2_blue_url": sign_url(b2_href),
                            "b4_red_url": sign_url(b4_href),
                            "b8_nir_url": sign_url(b8_href),
                            "b11_swir_url": sign_url(b11_href),
                            "provenance": "European Space Agency (ESA) Copernicus Sentinel data, indexed via Planetary Computer STAC. Scene metadata verified; vegetation indices not computed from downloaded pixels.",
                            "is_live": True,
                            "is_cached": False
                        }
        except Exception as e:
            logger.info(f"Planetary STAC query fallback: {str(e)}")

        # Check for a field-specific verified raster cache on STAC fallback as well.
        cached_fallback = self._load_verified_field_cache(field_id, center_lat, center_lon)
        if cached_fallback is not None:
            return cached_fallback

        # If no verified observation exists, report unavailable - NEVER fabricate fake numbers
        return {
            "status": "UNAVAILABLE",
            "data_type": "UNAVAILABLE",
            "provider": "Copernicus Sentinel-2 Level-2A (ESA)",
            "message": "No verified Sentinel-2 pixel-level observation is available for these field coordinates.",
            "acquisition_time": None,
            "crop_health_index": None,
            "crop_water_status_index": None,
            "cloud_cover_pct": None,
            "cloud_mask_applied": False,
            "is_live": False,
            "is_cached": False,
            "provenance": "Copernicus Data Space Ecosystem"
        }

    @staticmethod
    def _load_verified_field_cache(
        field_id: Optional[int],
        expected_lat: Optional[float] = None,
        expected_lon: Optional[float] = None,
    ) -> Optional[Dict[str, Any]]:
        if field_id is None:
            return None
        try:
            from services.raster_processing_service import RasterProcessingService

            cached = RasterProcessingService.get_verified_raster_results(
                field_id=field_id,
                expected_lat=expected_lat,
                expected_lon=expected_lon,
            )
            if not cached:
                return None
            meta = cached.get("scene_metadata", {})
            stats = cached.get("field_statistics", {})
            ndvi_data = stats.get("ndvi", {})
            ndmi_data = stats.get("ndmi", {})
            return {
                "status": "CACHED_VERIFIED_RASTER",
                "data_type": "MEASURED_FROM_DOWNLOADED_PIXELS",
                "provider": meta.get("provider"),
                "satellite": meta.get("satellite"),
                "sensor": meta.get("sensor"),
                "scene_id": meta.get("scene_id"),
                "acquisition_time": meta.get("acquisition_date"),
                "spatial_resolution_meters": meta.get("spatial_resolution_m"),
                "cloud_cover_pct": meta.get("cloud_cover_field_pct", meta.get("cloud_cover_scene_pct")),
                "cloud_cover_source": "FIELD_SCL_MASK" if meta.get("cloud_cover_field_pct") is not None else "SCENE_METADATA",
                "cloud_mask_applied": True,
                "crop_health_index": ndvi_data.get("mean"),
                "crop_health_pct": ndvi_data.get("crop_health_percentage"),
                "crop_water_status_index": ndmi_data.get("mean"),
                "crop_water_status_rating": ndmi_data.get("water_stress_status"),
                "bands_available": meta.get("bands_downloaded", []),
                "is_cached": True,
                "cache_age_days": cached.get("cache_age_days"),
                "data_freshness_label": cached.get("data_freshness_label"),
                "provenance": (
                    f"Field-specific verified raster cache for field {field_id}: "
                    f"{meta.get('scene_id')}. {cached.get('data_freshness_label', 'CACHED observation')}."
                ),
            }
        except Exception as e:
            logger.warning(f"Failed to read field-specific cached raster results: {e}")
            return None

    def query_historical_scenes(
        self,
        min_lon: float,
        min_lat: float,
        max_lon: float,
        max_lat: float,
        days_back: int = 90,
        limit: int = 6,
        field_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """
        Query real multi-temporal Sentinel-2 observations over the field bounding box
        from Planetary Computer STAC or CDSE catalogue.
        Never fabricates synthetic historical records if satellite catalog is unreachable.
        """
        # 0. Prefer a fresh, field-specific verified raster measurement when field_id is supplied.
        center_lat = (min_lat + max_lat) / 2.0
        center_lon = (min_lon + max_lon) / 2.0
        cached_measured = self._load_verified_field_cache(field_id, center_lat, center_lon)
        if cached_measured is not None:
            return cached_measured

        now = utc_now_naive()
        start_date = (now - timedelta(days=days_back)).strftime("%Y-%m-%d")
        end_date = now.strftime("%Y-%m-%d")

        search_payload = {
            "collections": ["sentinel-2-l2a"],
            "bbox": [min_lon, min_lat, max_lon, max_lat],
            "datetime": f"{start_date}/{end_date}",
            "query": {
                "eo:cloud_cover": {"lt": 35.0}
            },
            "sortby": [{"field": "datetime", "direction": "desc"}],
            "limit": limit
        }

        try:
            with httpx.Client(timeout=8.0) as client:
                resp = client.post(f"{PLANETARY_COMPUTER_STAC_URL}/search", json=search_payload)
                if resp.status_code == 200:
                    data = resp.json()
                    features = data.get("features", [])
                    if features:
                        results = []
                        for i, feat in enumerate(features):
                            props = feat.get("properties", {})
                            acq_date = (props.get("datetime") or "")[:10]
                            cloud = props.get("eo:cloud_cover")
                            results.append({
                                "id": i + 1,
                                "scene_id": feat.get("id"),
                                "recorded_date": acq_date,
                                "ndvi_value": None,
                                "ndwi_value": None,
                                "chlorophyll_spad": None,
                                "canopy_cover_pct": None,
                                "cloud_cover_pct": round(cloud, 1) if cloud is not None else None,
                                "health_status": "Metadata Only",
                                "layman_advice": (
                                    f"Sentinel-2 scene metadata verified for {acq_date or 'unknown date'}. "
                                    "Vegetation indices require a verified raster download/processing pass."
                                ),
                                "is_sample": False,
                                "data_type": "METADATA_ONLY",
                                "disclaimer": "Copernicus Sentinel-2 MSI L2A STAC observation metadata only; no index fabricated.",
                            })
                        return list(reversed(results))
        except Exception as e:
            logger.info(f"Live historical STAC search unavailable: {e}")

        # Check for a field-specific verified raster cache. Never reuse another
        # field's cache and never invent values for missing statistics.
        if field_id is not None:
            try:
                from services.raster_processing_service import RasterProcessingService

                cached = RasterProcessingService.get_verified_raster_results(field_id=field_id)
                if cached:
                    meta = cached.get("scene_metadata", {})
                    stats = cached.get("field_statistics", {})
                    ndvi_data = stats.get("ndvi", {})
                    ndmi_data = stats.get("ndmi", {})
                    return [
                        {
                            "id": 1,
                            "scene_id": meta.get("scene_id"),
                            "recorded_date": (meta.get("acquisition_date") or "")[:10],
                            "ndvi_value": ndvi_data.get("mean"),
                            "ndwi_value": ndmi_data.get("mean"),
                            "chlorophyll_spad": None,
                            "canopy_cover_pct": None,
                            "cloud_cover_pct": meta.get("cloud_cover_field_pct"),
                            "health_status": "Cached Observation",
                            "layman_advice": (
                                f"Field-specific verified raster cache for field {field_id}. "
                                f"{cached.get('data_freshness_label', 'CACHED observation')}."
                            ),
                            "is_sample": False,
                            "data_type": "MEASURED_FROM_DOWNLOADED_PIXELS",
                            "is_cached": True,
                            "disclaimer": "Copernicus Sentinel-2C MSI Level-2A BOA archive (cached, field-specific).",
                        }
                    ]
            except Exception:
                pass

        return []

    def get_status(self) -> Dict[str, Any]:
        """Check status of Copernicus Data Space credentials and endpoints."""
        token = self.authenticate()
        return {
            "provider": "Copernicus Data Space Ecosystem (ESA)",
            "portal_url": "https://dataspace.copernicus.eu/",
            "is_configured": self.is_configured,
            "is_authenticated": bool(token),
            "client_id_configured": self.client_id if self.is_configured else "NOT_SET",
            "supported_missions": ["Sentinel-2 Level-2A (10m Multispectral)", "Sentinel-1 GRD (10m SAR Radar)"],
            "access_method": "STAC API & OpenSearch Catalog"
        }
