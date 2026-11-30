"""
Dual-provider satellite intelligence: ISRO/NRSC Bhoonidhi + ESA Copernicus.

Every candidate carries an explicit ``data_type``:

* ``MEASURED_FROM_DOWNLOADED_PIXELS`` - a real index computed from downloaded
  raster pixels (Copernicus verified cache or a processed Bhoonidhi archive).
* ``METADATA_ONLY`` - the scene exists in the catalogue, but no pixel-level
  index was computed. Indices are ``None``; nothing is invented.
* ``UNAVAILABLE`` - no usable observation.

The selector never treats a metadata-only candidate as a measurement.
"""

import logging
from typing import Any, Dict, List, Optional

from adapters.copernicus_adapter import CopernicusSentinelAdapter
from adapters.isro_bhoonidhi_adapter import IsroBhoonidhiAdapter, SUPPORTED_COLLECTIONS
from services.bhoonidhi_raster_service import BhoonidhiRasterService
from services.raster_processing_service import RasterProcessingService

logger = logging.getLogger("geopulse.multisource")

MEASURED = "MEASURED_FROM_DOWNLOADED_PIXELS"
METADATA_ONLY = "METADATA_ONLY"
UNAVAILABLE = "UNAVAILABLE"


class MultiSourceSatelliteService:
    """Coordinates the two providers without substituting one for the other."""

    def __init__(self):
        self.bhoonidhi_adapter = IsroBhoonidhiAdapter()
        self.copernicus_adapter = CopernicusSentinelAdapter()

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------
    def evaluate_field_observations(
        self,
        min_lon: float,
        min_lat: float,
        max_lon: float,
        max_lat: float,
        crop_type: str = "Corn (Dent)",
        priority_need: str = "crop_health",
        field_id: int = 1,
        field_boundary_geojson: Optional[Dict[str, Any]] = None,
        field_boundary_wkt: Optional[str] = None,
    ) -> Dict[str, Any]:
        candidates: List[Dict[str, Any]] = []

        # 1. Copernicus candidate with independent failure isolation
        copernicus = None
        try:
            copernicus = self._copernicus_candidate(field_id)
            if copernicus is None:
                copernicus = self._copernicus_metadata_candidate(min_lon, min_lat, max_lon, max_lat, field_id)
            if copernicus:
                candidates.append(copernicus)
        except Exception as exc:
            logger.warning("Copernicus candidate evaluation failed independently: %s", exc)

        # 2. Bhoonidhi candidates with independent failure isolation
        try:
            candidates.extend(
                self._bhoonidhi_candidates(
                    min_lon=min_lon,
                    min_lat=min_lat,
                    max_lon=max_lon,
                    max_lat=max_lat,
                    field_id=field_id,
                    field_boundary_geojson=field_boundary_geojson,
                    field_boundary_wkt=field_boundary_wkt,
                )
            )
        except Exception as exc:
            logger.warning("Bhoonidhi candidate evaluation failed independently: %s", exc)

        if not candidates:
            return self._no_data_response(field_id, crop_type)

        selected, rationale = self._select(candidates, priority_need)
        return {
            "field_id": field_id,
            "crop_type": crop_type,
            "selected_observation": {
                "provider": selected.get("provider_name"),
                "provider_code": selected.get("provider_code"),
                "satellite_mission": selected.get("mission"),
                "sensor": selected.get("sensor"),
                "scene_id": selected.get("scene_id"),
                "collection_id": selected.get("collection_id"),
                "spatial_resolution": (
                    f"{selected['resolution_m']}m" if selected.get("resolution_m") is not None else None
                ),
                "observation_date": self._date_only(selected.get("acquisition_time")),
                "acquisition_time": selected.get("acquisition_time"),
                "cloud_cover_pct": selected.get("cloud_cover_pct"),
                "cloud_cover_source": selected.get("cloud_cover_source"),
                "cloud_mask_applied": selected.get("cloud_mask_applied"),
                "crop_health_pct": selected.get("crop_health_pct"),
                "crop_health_rating": selected.get("crop_health_rating"),
                "soil_water_status": selected.get("crop_water_status"),
                "data_type": selected.get("data_type"),
                "download_available": selected.get("download_available"),
                "order_required": selected.get("order_required"),
                "is_cached": selected.get("is_cached", False),
                "cache_age_days": selected.get("cache_age_days"),
                "data_freshness_label": selected.get("data_freshness_label"),
                "provenance": selected.get("provenance"),
            },
            "selection_rationale": rationale,
            "soil_moisture_retrieval_science": {
                "status": "NOT_IMPLEMENTED",
                "model": None,
                "radar_frequency_ghz": 5.405,
                "sensor_calibration": None,
                "physical_limitations": (
                    "No validated SAR soil-moisture retrieval model is implemented. "
                    "GeoPulse does not convert radar backscatter into a soil-moisture value."
                ),
            },
            "total_candidate_observations_evaluated": len(candidates),
            "candidates_summary": [
                {
                    "provider": c.get("provider_name"),
                    "provider_code": c.get("provider_code"),
                    "mission": c.get("mission"),
                    "sensor": c.get("sensor"),
                    "scene_id": c.get("scene_id"),
                    "collection_id": c.get("collection_id"),
                    "date": self._date_only(c.get("acquisition_time")),
                    "resolution": f"{c['resolution_m']}m" if c.get("resolution_m") is not None else None,
                    "cloud_pct": c.get("cloud_cover_pct"),
                    "cloud_cover_source": c.get("cloud_cover_source"),
                    "data_type": c.get("data_type"),
                    "download_available": c.get("download_available"),
                    "order_required": c.get("order_required"),
                }
                for c in candidates
            ],
            "provider_statuses": {
                "COPERNICUS_ESA": {
                    "provider_name": "Copernicus Data Space Ecosystem (ESA)",
                    "status": "MEASURED_FROM_DOWNLOADED_PIXELS" if copernicus and copernicus.get("data_type") == MEASURED else ("METADATA_ONLY" if copernicus else "UNAVAILABLE"),
                    "candidate_available": bool(copernicus),
                    "is_configured": self.copernicus_adapter.is_configured,
                },
                "ISRO_BHOONIDHI": {
                    "provider_name": "ISRO / NRSC Bhoonidhi",
                    "status": "MEASURED_FROM_DOWNLOADED_PIXELS" if any(c.get("provider_code") == "ISRO_BHOONIDHI" and c.get("data_type") == MEASURED for c in candidates) else ("METADATA_ONLY" if any(c.get("provider_code") == "ISRO_BHOONIDHI" for c in candidates) else ("UNCONFIGURED" if not self.bhoonidhi_adapter.is_configured else "UNAVAILABLE")),
                    "candidate_available": any(c.get("provider_code") == "ISRO_BHOONIDHI" for c in candidates),
                    "is_configured": self.bhoonidhi_adapter.is_configured,
                },
            },
            "multi_source_guarantee": (
                "ISRO Bhoonidhi and Copernicus Sentinel-2 are evaluated independently. "
                "Catalogue metadata and pixel-level measurements are labelled separately; "
                "no provider's missing value is replaced by another provider's number."
            ),
        }

    # ------------------------------------------------------------------
    # Copernicus candidate
    # ------------------------------------------------------------------
    def _copernicus_candidate(self, field_id: int) -> Optional[Dict[str, Any]]:
        cached = None
        try:
            cached = RasterProcessingService.get_verified_raster_results(field_id=field_id)
        except Exception as exc:
            logger.warning("Copernicus raster cache lookup failed: %s", exc)

        if cached:
            meta = cached.get("scene_metadata", {})
            stats = cached.get("field_statistics", {})
            ndvi = stats.get("ndvi", {})
            ndmi = stats.get("ndmi", {})
            return self._candidate(
                provider_code="COPERNICUS_ESA",
                provider_name="Copernicus Data Space Ecosystem (ESA)",
                mission=meta.get("satellite"),
                sensor=meta.get("sensor"),
                resolution_m=meta.get("spatial_resolution_m"),
                cloud_cover_pct=meta.get("cloud_cover_field_pct"),
                cloud_cover_source="FIELD_SCL_MASK",
                cloud_mask_applied=True,
                acquisition_time=meta.get("acquisition_date"),
                crop_health_pct=ndvi.get("crop_health_percentage"),
                crop_health_rating=ndvi.get("vigor_classification"),
                crop_water_status=ndmi.get("water_stress_status"),
                scene_id=meta.get("scene_id"),
                provenance=cached.get("processing_metrics", {}).get("provenance")
                or "Copernicus Sentinel-2 Level-2A verified raster cache",
                data_type=MEASURED,
                is_cached=True,
                cache_age_days=cached.get("cache_age_days"),
                data_freshness_label=cached.get("data_freshness_label"),
            )

        # No verified pixel cache; the caller will request a metadata-only STAC
        # lookup using the field bounding box.
        return None

    def _copernicus_metadata_candidate(
        self,
        min_lon: float,
        min_lat: float,
        max_lon: float,
        max_lat: float,
        field_id: int,
    ) -> Optional[Dict[str, Any]]:
        try:
            scene = self.copernicus_adapter.query_latest_scene(
                min_lon=min_lon,
                min_lat=min_lat,
                max_lon=max_lon,
                max_lat=max_lat,
                field_id=field_id,
            )
        except Exception as exc:
            logger.warning("Copernicus STAC metadata lookup failed: %s", exc)
            return None

        if not scene or scene.get("status") == "UNAVAILABLE":
            return None
        return self._candidate(
            provider_code="COPERNICUS_ESA",
            provider_name="Copernicus Data Space Ecosystem (ESA)",
            mission=scene.get("satellite"),
            sensor=scene.get("sensor"),
            resolution_m=scene.get("spatial_resolution_meters"),
            cloud_cover_pct=scene.get("cloud_cover_pct"),
            cloud_cover_source=scene.get("cloud_cover_source"),
            cloud_mask_applied=False,
            acquisition_time=scene.get("acquisition_time"),
            crop_health_pct=None,
            crop_health_rating=None,
            crop_water_status=None,
            scene_id=scene.get("scene_id"),
            provenance=scene.get("provenance"),
            data_type=METADATA_ONLY,
        )

    # ------------------------------------------------------------------
    # Bhoonidhi candidates
    # ------------------------------------------------------------------
    def _bhoonidhi_candidates(
        self,
        min_lon: float,
        min_lat: float,
        max_lon: float,
        max_lat: float,
        field_id: int,
        field_boundary_geojson: Optional[Dict[str, Any]],
        field_boundary_wkt: Optional[str],
    ) -> List[Dict[str, Any]]:
        candidates: List[Dict[str, Any]] = []
        measured_scene_ids = set()

        # 1. A previously processed Bhoonidhi archive for this exact field.
        cached = None
        try:
            cached = BhoonidhiRasterService.load_cached_result(field_id=field_id)
        except Exception as exc:
            logger.warning("Bhoonidhi raster cache lookup failed: %s", exc)

        if cached:
            meta = cached.get("scene_metadata", {})
            stats = cached.get("field_statistics", {})
            ndvi = stats.get("ndvi", {})
            ndmi = stats.get("ndmi", {})
            product_id = meta.get("product_id")
            if product_id:
                measured_scene_ids.add(product_id)
            candidates.append(
                self._candidate(
                    provider_code="ISRO_BHOONIDHI",
                    provider_name="ISRO / NRSC Bhoonidhi (India)",
                    mission=meta.get("satellite"),
                    sensor=meta.get("sensor"),
                    resolution_m=meta.get("output_resolution_m"),
                    cloud_cover_pct=None,
                    cloud_cover_source="NOT_PROVIDED_IN_PRODUCT",
                    cloud_mask_applied=False,
                    acquisition_time=meta.get("acquisition_date"),
                    crop_health_pct=ndvi.get("crop_health_percentage"),
                    crop_health_rating=None,
                    crop_water_status=None,
                    scene_id=product_id,
                    collection_id=cached.get("collection_id"),
                    provenance=cached.get("provenance"),
                    data_type=MEASURED,
                    is_cached=True,
                    cache_age_days=cached.get("cache_age_days"),
                    data_freshness_label=cached.get("data_freshness_label"),
                    download_available=True,
                )
            )

        # 2. Live catalogue search (metadata only).
        products: List[Dict[str, Any]] = []
        if self.bhoonidhi_adapter.is_configured:
            try:
                if field_boundary_geojson:
                    products = self.bhoonidhi_adapter.search_field(
                        field_boundary_geojson,
                        collections=list(SUPPORTED_COLLECTIONS),
                        limit=5,
                    )
                else:
                    products = self.bhoonidhi_adapter.search_products(
                        min_lon, min_lat, max_lon, max_lat,
                        collections=list(SUPPORTED_COLLECTIONS),
                        limit=5,
                    )
            except Exception as exc:
                logger.warning("Bhoonidhi catalogue search failed: %s", exc)

        for product in products:
            if product.get("product_id") in measured_scene_ids:
                continue
            candidates.append(
                self._candidate(
                    provider_code="ISRO_BHOONIDHI",
                    provider_name="ISRO / NRSC Bhoonidhi (India)",
                    mission=product.get("mission"),
                    sensor=product.get("sensor"),
                    resolution_m=product.get("spatial_resolution_m"),
                    cloud_cover_pct=product.get("cloud_cover_pct"),
                    cloud_cover_source=product.get("cloud_cover_source"),
                    cloud_mask_applied=False,
                    acquisition_time=product.get("acquisition_time"),
                    crop_health_pct=None,
                    crop_health_rating=None,
                    crop_water_status=None,
                    scene_id=product.get("product_id"),
                    collection_id=product.get("collection_id"),
                    provenance=product.get("provenance"),
                    data_type=METADATA_ONLY,
                    download_available=product.get("download_available"),
                    order_required=product.get("order_required"),
                )
            )

        return candidates

    # ------------------------------------------------------------------
    # Selection
    # ------------------------------------------------------------------
    @staticmethod
    def _select(candidates: List[Dict[str, Any]], priority_need: str):
        measured = [c for c in candidates if c.get("data_type") == MEASURED and c.get("crop_health_pct") is not None]

        if priority_need == "all_weather":
            sar_measured = [c for c in measured if c.get("sensor_type") == "SYNTHETIC_APERTURE_RADAR_C_BAND"]
            if sar_measured:
                return sar_measured[0], "Selected a measured all-weather SAR observation."
            return (
                measured[0] if measured else candidates[0],
                "No validated SAR soil-moisture measurement is available; "
                + ("selected the best measured optical observation." if measured else "only catalogue metadata is available."),
            )

        if measured:
            def sort_key(c: Dict[str, Any]):
                cloud = c.get("cloud_cover_pct")
                return (
                    0 if cloud is not None else 1,
                    cloud if cloud is not None else 999.0,
                    c.get("resolution_m") if c.get("resolution_m") is not None else 9999.0,
                )

            best = sorted(measured, key=sort_key)[0]
            return (
                best,
                "Selected a pixel-level measured observation from "
                f"{best.get('provider_name')} (scene {best.get('scene_id')}); "
                f"data type {best.get('data_type')}.",
            )

        # No measurements: prefer a downloadable optical scene with known low cloud,
        # but clearly report that no index is available.
        metadata = [c for c in candidates if c.get("data_type") == METADATA_ONLY]
        if metadata:
            def meta_key(c: Dict[str, Any]):
                cloud = c.get("cloud_cover_pct")
                return (
                    0 if c.get("download_available") else 1,
                    0 if cloud is not None else 1,
                    cloud if cloud is not None else 999.0,
                )

            best = sorted(metadata, key=meta_key)[0]
            return (
                best,
                "No pixel-level index is available. Selected catalogue metadata from "
                f"{best.get('provider_name')} (scene {best.get('scene_id')}); "
                "download and process the raster to obtain a measured NDVI/NDMI.",
            )

        return candidates[0], "No measured observation is available; returning an unavailable candidate."

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _date_only(value: Optional[str]) -> Optional[str]:
        if not value:
            return None
        return str(value)[:10]

    @staticmethod
    def _candidate(**kwargs: Any) -> Dict[str, Any]:
        return {
            "provider_code": kwargs.get("provider_code"),
            "provider_name": kwargs.get("provider_name"),
            "mission": kwargs.get("mission"),
            "sensor": kwargs.get("sensor"),
            "sensor_type": kwargs.get("sensor_type"),
            "resolution_m": kwargs.get("resolution_m"),
            "cloud_cover_pct": kwargs.get("cloud_cover_pct"),
            "cloud_cover_source": kwargs.get("cloud_cover_source"),
            "cloud_mask_applied": kwargs.get("cloud_mask_applied", False),
            "acquisition_time": kwargs.get("acquisition_time"),
            "crop_health_pct": kwargs.get("crop_health_pct"),
            "crop_health_rating": kwargs.get("crop_health_rating"),
            "crop_water_status": kwargs.get("crop_water_status"),
            "scene_id": kwargs.get("scene_id"),
            "collection_id": kwargs.get("collection_id"),
            "provenance": kwargs.get("provenance"),
            "data_type": kwargs.get("data_type", UNAVAILABLE),
            "download_available": kwargs.get("download_available"),
            "order_required": kwargs.get("order_required"),
            "is_cached": kwargs.get("is_cached", False),
            "cache_age_days": kwargs.get("cache_age_days"),
            "data_freshness_label": kwargs.get("data_freshness_label"),
        }

    @staticmethod
    def _no_data_response(field_id: int, crop_type: str) -> Dict[str, Any]:
        return {
            "field_id": field_id,
            "crop_type": crop_type,
            "selected_observation": {
                "provider": None,
                "provider_code": None,
                "satellite_mission": None,
                "sensor": None,
                "scene_id": None,
                "collection_id": None,
                "spatial_resolution": None,
                "observation_date": None,
                "acquisition_time": None,
                "cloud_cover_pct": None,
                "cloud_cover_source": None,
                "cloud_mask_applied": False,
                "crop_health_pct": None,
                "crop_health_rating": None,
                "soil_water_status": None,
                "data_type": UNAVAILABLE,
                "download_available": False,
                "order_required": False,
                "is_cached": False,
                "cache_age_days": None,
                "data_freshness_label": None,
                "provenance": None,
            },
            "selection_rationale": (
                "No catalogue metadata or verified raster measurement is available for this field. "
                "No value was fabricated."
            ),
            "soil_moisture_retrieval_science": {
                "status": "NOT_IMPLEMENTED",
                "model": None,
                "physical_limitations": "No validated SAR soil-moisture retrieval model is implemented.",
            },
            "total_candidate_observations_evaluated": 0,
            "candidates_summary": [],
            "multi_source_guarantee": "No provider is substituted for another; missing data is reported as unavailable.",
        }
