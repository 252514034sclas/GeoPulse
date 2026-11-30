"""
Official ISRO / NRSC Bhoonidhi adapter.

This module talks to the public Bhoonidhi STAC gateway
(https://bhoonidhi-api.nrsc.gov.in) and never invents scene metadata or
vegetation indices. When a product is only catalogued (Online=N) or when the
raster bands have not been downloaded, the adapter reports that state
explicitly instead of returning a placeholder measurement.
"""

import hashlib
import json
import logging
import os
import time
import zipfile
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional

import httpx

logger = logging.getLogger("geopulse.bhoonidhi")

BHOONIDHI_BASE_URL = os.getenv("BHOONIDHI_API_BASE_URL", "https://bhoonidhi-api.nrsc.gov.in").rstrip("/")
BHOONIDHI_PORTAL_URL = "https://bhoonidhi.nrsc.gov.in"

# Collections explicitly requested by the GeoPulse mission. The live catalogue
# currently exposes these identifiers; anything else is still searchable.
SUPPORTED_COLLECTIONS = (
    "ResourceSat-2_LISS3_L2",
    "ResourceSat-2A_LISS3_L2",
    "EOS-04_SAR-MRS_L2A",
    "EOS-04_SAR-MRS_L2B",
    "EOS-04_SAR-MRS_SM",
)

LISS3_COLLECTIONS = {"ResourceSat-2_LISS3_L2", "ResourceSat-2A_LISS3_L2"}
SAR_COLLECTIONS = {"EOS-04_SAR-MRS_L2A", "EOS-04_SAR-MRS_L2B", "EOS-04_SAR-MRS_SM"}

COLLECTION_PROFILES: Dict[str, Dict[str, Any]] = {
    "ResourceSat-2_LISS3_L2": {
        "mission": "Resourcesat-2",
        "sensor": "LISS-III",
        "sensor_type": "OPTICAL_MULTISPECTRAL",
        "spatial_resolution_m": 23.5,
        "bands": {"B2": "Green", "B3": "Red", "B4": "NIR", "B5": "SWIR"},
        "index_capability": ["NDVI", "NDMI"],
    },
    "ResourceSat-2A_LISS3_L2": {
        "mission": "Resourcesat-2A",
        "sensor": "LISS-III",
        "sensor_type": "OPTICAL_MULTISPECTRAL",
        "spatial_resolution_m": 23.5,
        "bands": {"B2": "Green", "B3": "Red", "B4": "NIR", "B5": "SWIR"},
        "index_capability": ["NDVI", "NDMI"],
    },
    "EOS-04_SAR-MRS_L2A": {
        "mission": "EOS-04",
        "sensor": "SAR-MRS",
        "sensor_type": "SYNTHETIC_APERTURE_RADAR_C_BAND",
        "spatial_resolution_m": 25.0,
        "polarization": "DH",
        "bands": {},
        "index_capability": [],
        "soil_moisture_retrieval": "NOT_IMPLEMENTED",
    },
    "EOS-04_SAR-MRS_L2B": {
        "mission": "EOS-04",
        "sensor": "SAR-MRS",
        "sensor_type": "SYNTHETIC_APERTURE_RADAR_C_BAND",
        "spatial_resolution_m": 25.0,
        "polarization": "DH",
        "bands": {},
        "index_capability": [],
        "soil_moisture_retrieval": "NOT_IMPLEMENTED",
    },
    "EOS-04_SAR-MRS_SM": {
        "mission": "EOS-04",
        "sensor": "SAR-MRS",
        "sensor_type": "SYNTHETIC_APERTURE_RADAR_C_BAND",
        "spatial_resolution_m": 500.0,
        "polarization": "DH",
        "bands": {},
        "index_capability": [],
        "soil_moisture_product": "LEVEL_3_REGIONAL_SOIL_MOISTURE",
        "units": "m^3/m^3",
        "radar_frequency_ghz": 5.405,
        "soil_moisture_retrieval": "REGIONAL_500M_SCANSAR_SM",
    },
}


class BhoonidhiAPIError(RuntimeError):
    """Raised when the Bhoonidhi gateway returns a terminal error."""

    def __init__(self, status_code: int, message: str, endpoint: Optional[str] = None):
        self.status_code = status_code
        self.endpoint = endpoint
        prefix = f"Bhoonidhi {endpoint or 'request'} failed"
        super().__init__(f"{prefix} (HTTP {status_code}): {message}")


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _as_float(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


class IsroBhoonidhiAdapter:
    """
    Official adapter for the ISRO / NRSC Bhoonidhi Earth Observation platform.

    Authentication
    --------------
    POST {base}/auth/token with {"userId", "password", "grant_type": "password"}.
    The bearer token is cached until shortly before its advertised expiry and is
    refreshed once automatically on HTTP 401.

    Catalogue / search
    ------------------
    GET  {base}/data/collections
    POST {base}/data/search   (STAC search; bbox and/or GeoJSON `intersects`)

    Delivery
    --------
    GET  {base}/download?id=<product_id>&collection=<collection_id>
    Only products whose STAC property ``Online`` is ``Y`` are downloaded.
    ``Online=N`` products are returned as ORDER_REQUIRED together with the
    Browse & Order portal link; GeoPulse does not fabricate an order response.
    """

    def __init__(self, transport: Optional[httpx.BaseTransport] = None):
        try:
            from dotenv import load_dotenv

            load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
        except Exception:
            pass

        raw_u = os.getenv("BHOONIDHI_USER_ID", "").strip()
        raw_p = os.getenv("BHOONIDHI_PASSWORD", "").strip()
        alt_u = os.getenv("ISRO_BHOONIDHI_USERNAME", "").strip()
        alt_p = os.getenv("ISRO_BHOONIDHI_PASSWORD", "").strip()

        self.user_id = raw_u if (raw_u and not raw_u.startswith("your_")) else alt_u
        self.password = raw_p if (raw_p and not raw_p.startswith("your_")) else alt_p

        self.base_url = os.getenv("BHOONIDHI_API_BASE_URL", BHOONIDHI_BASE_URL).rstrip("/")
        self.verify_tls = _env_bool("BHOONIDHI_VERIFY_TLS", True)
        self.timeout = float(os.getenv("BHOONIDHI_TIMEOUT_SECONDS", "30"))
        self.max_retries = int(os.getenv("BHOONIDHI_MAX_RETRIES", "3"))

        self._transport = transport
        self._access_token: Optional[str] = None
        self._token_expires_at: float = 0.0
        self._last_error: Optional[str] = None

    # ------------------------------------------------------------------
    # Configuration / token lifecycle
    # ------------------------------------------------------------------
    @property
    def is_configured(self) -> bool:
        return bool(self.user_id and self.password and not self.user_id.startswith("your_"))

    def _client(self, timeout: Optional[float] = None) -> httpx.Client:
        kwargs: Dict[str, Any] = {
            "timeout": timeout or self.timeout,
            "verify": self.verify_tls,
            "follow_redirects": True,
        }
        if self._transport is not None:
            kwargs["transport"] = self._transport
        return httpx.Client(**kwargs)

    def authenticate(self, force: bool = False) -> Optional[str]:
        """Return a cached bearer token, refreshing it when required."""
        if not self.is_configured:
            logger.info("Bhoonidhi credentials are not configured (BHOONIDHI_USER_ID / BHOONIDHI_PASSWORD).")
            return None

        now = time.time()
        if not force and self._access_token and now < (self._token_expires_at - 60):
            return self._access_token

        payload = {
            "userId": self.user_id,
            "password": self.password,
            "grant_type": "password",
        }
        try:
            with self._client(timeout=min(self.timeout, 20.0)) as client:
                resp = client.post(
                    f"{self.base_url}/auth/token",
                    json=payload,
                    headers={"Content-Type": "application/json", "Accept": "application/json"},
                )
        except httpx.HTTPError as exc:
            self._last_error = f"network error during authentication: {exc}"
            logger.warning("Bhoonidhi authentication network error: %s", exc)
            return None

        if resp.status_code != 200:
            self._last_error = f"authentication HTTP {resp.status_code}"
            logger.warning("Bhoonidhi authentication failed with HTTP %s: %s", resp.status_code, resp.text[:200])
            return None

        try:
            data = resp.json()
        except ValueError:
            self._last_error = "authentication returned non-JSON body"
            logger.warning("Bhoonidhi authentication returned a non-JSON body.")
            return None

        token = data.get("access_token") or data.get("token")
        if not token:
            self._last_error = "authentication response did not contain an access token"
            logger.warning("Bhoonidhi authentication response did not contain an access token.")
            return None

        expires_in = int(data.get("expires_in", 3600) or 3600)
        self._access_token = token
        self._token_expires_at = now + max(60, expires_in)
        self._last_error = None
        logger.info("Authenticated with the ISRO Bhoonidhi API.")
        return self._access_token

    # ------------------------------------------------------------------
    # HTTP helper with retry/backoff and 401 refresh
    # ------------------------------------------------------------------
    def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
        retries: Optional[int] = None,
    ) -> httpx.Response:
        token = self.authenticate()
        if not token:
            raise BhoonidhiAPIError(401, "not authenticated; check BHOONIDHI_USER_ID and BHOONIDHI_PASSWORD", path)

        attempts = self.max_retries if retries is None else retries
        last_error: Optional[str] = None

        for attempt in range(attempts + 1):
            headers = {
                "Authorization": f"Bearer {token}",
                "Accept": "application/json",
            }
            if json_body is not None:
                headers["Content-Type"] = "application/json"

            try:
                with self._client() as client:
                    resp = client.request(method, f"{self.base_url}{path}", json=json_body, params=params, headers=headers)
            except httpx.HTTPError as exc:
                last_error = f"network error: {exc}"
                if attempt < attempts:
                    time.sleep(min(2 ** attempt, 10))
                    continue
                raise BhoonidhiAPIError(0, last_error, path) from exc

            if resp.status_code == 401 and attempt == 0:
                logger.info("Bhoonidhi token rejected (HTTP 401); refreshing once.")
                token = self.authenticate(force=True)
                if not token:
                    raise BhoonidhiAPIError(401, "token refresh failed", path)
                continue

            if resp.status_code in (429, 500, 502, 503, 504) and attempt < attempts:
                retry_after = resp.headers.get("Retry-After")
                try:
                    wait = float(retry_after) if retry_after else float(min(2 ** (attempt + 1), 20))
                except ValueError:
                    wait = float(min(2 ** (attempt + 1), 20))
                logger.warning("Bhoonidhi %s returned HTTP %s; retrying in %.1fs", path, resp.status_code, wait)
                time.sleep(wait)
                continue

            if resp.status_code >= 400:
                self._last_error = f"HTTP {resp.status_code}: {resp.text[:200]}"
                raise BhoonidhiAPIError(resp.status_code, resp.text[:300], path)

            return resp

        raise BhoonidhiAPIError(0, last_error or "request failed after retries", path)

    # ------------------------------------------------------------------
    # Catalogue
    # ------------------------------------------------------------------
    def get_collections(self) -> List[Dict[str, Any]]:
        """Return the live Bhoonidhi collection register (never a hardcoded list)."""
        if not self.is_configured:
            return []
        try:
            resp = self._request("GET", "/data/collections")
        except BhoonidhiAPIError as exc:
            logger.warning("Unable to fetch Bhoonidhi collections: %s", exc)
            return []

        payload = resp.json()
        raw = payload.get("collections", []) if isinstance(payload, dict) else payload
        if not isinstance(raw, list):
            return []

        normalized: List[Dict[str, Any]] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            collection_id = item.get("id") or item.get("collection_id")
            if not collection_id:
                continue
            profile = COLLECTION_PROFILES.get(collection_id, {})
            normalized.append(
                {
                    "collection_id": collection_id,
                    "title": item.get("title") or item.get("description") or collection_id,
                    "description": item.get("description"),
                    "mission": profile.get("mission"),
                    "sensor": profile.get("sensor"),
                    "sensor_type": profile.get("sensor_type"),
                    "spatial_resolution_m": profile.get("spatial_resolution_m"),
                    "bands": profile.get("bands", {}),
                    "index_capability": profile.get("index_capability", []),
                    "soil_moisture_retrieval": profile.get("soil_moisture_retrieval", "N/A"),
                    "extent": item.get("extent"),
                    "license": item.get("license"),
                    "providers": item.get("providers"),
                    "supported_by_geopulse": collection_id in SUPPORTED_COLLECTIONS,
                }
            )
        return normalized

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------
    @staticmethod
    def _feature_to_product(feature: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if not isinstance(feature, dict):
            return None
        product_id = feature.get("id")
        if not product_id:
            return None
        collection_id = feature.get("collection") or ""
        props = feature.get("properties") or {}
        assets = feature.get("assets") or {}
        profile = COLLECTION_PROFILES.get(collection_id, {})

        online = str(props.get("Online", "")).strip().upper()
        item_status = props.get("ItemStatus")
        platform = props.get("Platform")
        instrument = props.get("Instrument") or props.get("Sensor")

        cloud = None
        for key in ("eo:cloud_cover", "cloud_cover", "CloudCover", "cloudCover"):
            if props.get(key) is not None:
                cloud = _as_float(props.get(key))
                break
        if cloud is None and isinstance(props.get("Quality"), str):
            # Some Bhoonidhi records expose a "Quality" string; only accept a
            # clear percentage, otherwise leave cloud cover unknown.
            quality = props["Quality"]
            if "%" in quality:
                try:
                    cloud = float(quality.split("%")[0].strip().split()[-1])
                except (ValueError, IndexError):
                    cloud = None

        metadata_asset = assets.get("metadata") or {}
        thumbnail_asset = assets.get("thumbnail") or {}

        return {
            "product_id": product_id,
            "collection_id": collection_id,
            "mission": profile.get("mission") or platform,
            "sensor": profile.get("sensor") or instrument,
            "sensor_type": profile.get("sensor_type"),
            "acquisition_time": props.get("datetime"),
            "spatial_resolution_m": profile.get("spatial_resolution_m"),
            "cloud_cover_pct": round(cloud, 2) if cloud is not None else None,
            "cloud_cover_source": "STAC_PROPERTY" if cloud is not None else "NOT_PROVIDED",
            "online": online or None,
            "item_status": item_status,
            "download_available": online == "Y",
            "order_required": online == "N",
            "metadata_url": metadata_asset.get("href"),
            "thumbnail_url": thumbnail_asset.get("href"),
            "platform": platform,
            "instrument": instrument,
            "product_code": props.get("ProductCode"),
            "processing_level": props.get("Processing_Level") or props.get("processing_level"),
            "path": props.get("Path"),
            "row": props.get("Row"),
            "data_type": "METADATA_ONLY",
            "provenance": (
                "ISRO / NRSC Bhoonidhi STAC catalogue "
                f"(collection {collection_id or 'unknown'}); scene metadata only, "
                "vegetation indices require a verified raster download."
            ),
        }

    def search_products(
        self,
        min_lon: float,
        min_lat: float,
        max_lon: float,
        max_lat: float,
        collection: Optional[str] = None,
        collections: Optional[Iterable[str]] = None,
        intersects: Optional[Dict[str, Any]] = None,
        limit: int = 10,
        datetime_range: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Search the live Bhoonidhi STAC catalogue for products over a bbox/polygon."""
        if not self.is_configured:
            return []

        body: Dict[str, Any] = {
            "bbox": [float(min_lon), float(min_lat), float(max_lon), float(max_lat)],
            "limit": max(1, min(int(limit), 100)),
        }
        selected_collections = list(collections) if collections else ([collection] if collection else [])
        if selected_collections:
            body["collections"] = selected_collections
        # NOTE: Do NOT send `intersects` to Bhoonidhi STAC gateway. The APISIX gateway returns
        # an empty body when `intersects` is present. We use `bbox` for server-side spatial query
        # and do exact polygon intersection filtering client-side below.
        if datetime_range:
            body["datetime"] = datetime_range

        try:
            resp = self._request("POST", "/data/search", json_body=body)
        except BhoonidhiAPIError as exc:
            logger.warning("Bhoonidhi search failed: %s", exc)
            return []

        if not resp.text or not resp.text.strip():
            logger.warning("Bhoonidhi search returned empty body.")
            return []

        try:
            payload = resp.json()
        except Exception as exc:
            logger.warning("Bhoonidhi search returned non-JSON body: %s", exc)
            return []

        features = payload.get("features", []) if isinstance(payload, dict) else []
        products: List[Dict[str, Any]] = []

        field_poly = None
        if intersects:
            try:
                from shapely.geometry import shape
                geom_dict = intersects if intersects.get("type") != "Feature" else intersects.get("geometry")
                field_poly = shape(geom_dict)
            except Exception:
                field_poly = None

        for feature in features:
            if field_poly is not None and feature.get("geometry"):
                try:
                    from shapely.geometry import shape
                    feat_shape = shape(feature["geometry"])
                    if not field_poly.intersects(feat_shape):
                        continue
                except Exception:
                    pass

            product = self._feature_to_product(feature)
            if product:
                products.append(product)
        return products

    def search_field(
        self,
        field_boundary_geojson: Dict[str, Any],
        collection: Optional[str] = None,
        collections: Optional[Iterable[str]] = None,
        limit: int = 10,
        datetime_range: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Search using the field's exact GeoJSON polygon (falls back to its bbox)."""
        bbox = self._geojson_bbox(field_boundary_geojson)
        if bbox is None:
            raise ValueError("field_boundary_geojson does not contain usable coordinates")
        return self.search_products(
            min_lon=bbox[0],
            min_lat=bbox[1],
            max_lon=bbox[2],
            max_lat=bbox[3],
            collection=collection,
            collections=collections,
            intersects=field_boundary_geojson,
            limit=limit,
            datetime_range=datetime_range,
        )

    @staticmethod
    def _geojson_bbox(geometry: Dict[str, Any]) -> Optional[List[float]]:
        coords: List[List[float]] = []

        def walk(node: Any) -> None:
            if isinstance(node, (list, tuple)):
                if len(node) >= 2 and all(isinstance(v, (int, float)) for v in node[:2]):
                    coords.append([float(node[0]), float(node[1])])
                else:
                    for child in node:
                        walk(child)

        if not isinstance(geometry, dict):
            return None
        if geometry.get("type") == "Feature":
            walk((geometry.get("geometry") or {}).get("coordinates"))
        else:
            walk(geometry.get("coordinates"))
        if not coords:
            return None
        xs = [c[0] for c in coords]
        ys = [c[1] for c in coords]
        return [min(xs), min(ys), max(xs), max(ys)]

    # ------------------------------------------------------------------
    # Download and integrity validation
    # ------------------------------------------------------------------
    def download_product(
        self,
        product_id: str,
        collection_id: str,
        dest_dir: str,
        *,
        min_bytes: int = 1_000_000,
    ) -> Dict[str, Any]:
        """
        Stream an Online=Y product to disk, then validate the archive.

        Raises BhoonidhiAPIError for HTTP failures and ValueError for an
        archive that fails integrity checks. Nothing is cached on failure.
        """
        if not product_id or not collection_id:
            raise ValueError("product_id and collection_id are required")
        os.makedirs(dest_dir, exist_ok=True)

        token = self.authenticate()
        if not token:
            raise BhoonidhiAPIError(401, "not authenticated", "/download")

        dest_path = os.path.join(dest_dir, f"{product_id}.zip")
        if os.path.exists(dest_path) and os.path.getsize(dest_path) >= min_bytes:
            try:
                validated = self._validate_archive(dest_path, product_id, collection_id)
                logger.info("Product %s already downloaded and verified on disk. Skipping re-download.", product_id)
                validated["reused_existing"] = True
                return validated
            except Exception as exc:
                logger.warning("Existing archive for %s failed validation (%s); re-downloading.", product_id, exc)

        partial_path = dest_path + ".part"
        attempts = self.max_retries
        last_error: Optional[str] = None

        for attempt in range(attempts + 1):
            try:
                with self._client(timeout=max(self.timeout, 120.0)) as client:
                    with client.stream(
                        "GET",
                        f"{self.base_url}/download",
                        params={"id": product_id, "collection": collection_id},
                        headers={"Authorization": f"Bearer {token}", "Accept": "application/zip, application/octet-stream"},
                    ) as resp:
                        if resp.status_code == 401 and attempt == 0:
                            token = self.authenticate(force=True)
                            if not token:
                                raise BhoonidhiAPIError(401, "token refresh failed", "/download")
                            continue
                        if resp.status_code in (429, 500, 502, 503, 504) and attempt < attempts:
                            retry_after = resp.headers.get("Retry-After")
                            try:
                                wait = float(retry_after) if retry_after else float(min(2 ** (attempt + 1), 20))
                            except ValueError:
                                wait = float(min(2 ** (attempt + 1), 20))
                            logger.warning("Bhoonidhi download HTTP %s; retrying in %.1fs", resp.status_code, wait)
                            time.sleep(wait)
                            continue
                        if resp.status_code != 200:
                            raise BhoonidhiAPIError(resp.status_code, resp.text[:300], "/download")

                        content_type = (resp.headers.get("content-type") or "").lower()
                        if "json" in content_type or "html" in content_type:
                            raise BhoonidhiAPIError(
                                resp.status_code,
                                f"download returned {content_type or 'non-archive'} instead of a ZIP archive",
                                "/download",
                            )

                        total = 0
                        with open(partial_path, "wb") as handle:
                            for chunk in resp.iter_bytes(256 * 1024):
                                if chunk:
                                    handle.write(chunk)
                                    total += len(chunk)
            except httpx.HTTPError as exc:
                last_error = f"network error: {exc}"
                if attempt < attempts:
                    time.sleep(min(2 ** attempt, 10))
                    continue
                raise BhoonidhiAPIError(0, last_error, "/download") from exc

            if total < min_bytes:
                try:
                    os.remove(partial_path)
                except OSError:
                    pass
                raise ValueError(
                    f"Downloaded archive is only {total} bytes (expected at least {min_bytes}); refusing to use it."
                )

            os.replace(partial_path, dest_path)
            return self._validate_archive(dest_path, product_id, collection_id)

        raise BhoonidhiAPIError(0, last_error or "download failed after retries", "/download")

    def _validate_archive(self, path: str, product_id: str, collection_id: str) -> Dict[str, Any]:
        with open(path, "rb") as handle:
            magic = handle.read(4)
        if magic[:2] != b"PK":
            raise ValueError(f"{product_id}: downloaded file is not a ZIP archive (magic={magic!r})")

        try:
            archive = zipfile.ZipFile(path)
        except zipfile.BadZipFile as exc:
            raise ValueError(f"{product_id}: corrupt ZIP archive: {exc}") from exc

        with archive:
            bad_entry = archive.testzip()
            if bad_entry is not None:
                raise ValueError(f"{product_id}: ZIP entry failed CRC validation: {bad_entry}")
            names = archive.namelist()
            if not names:
                raise ValueError(f"{product_id}: ZIP archive is empty")

            required: List[str] = []
            if collection_id in LISS3_COLLECTIONS:
                required = ["BAND3.tif", "BAND4.tif", "BAND5.tif"]
            elif collection_id in SAR_COLLECTIONS:
                required = [".tif"]
            missing = [token for token in required if not any(token in name for name in names)]
            if missing:
                raise ValueError(f"{product_id}: archive is missing required entries: {missing}")

            metadata = None
            for name in names:
                if name.endswith(".meta") or name.endswith("BAND_META.txt"):
                    try:
                        metadata = self._parse_meta_text(archive.read(name).decode("utf-8", "replace"))
                    except Exception:
                        metadata = None
                    if metadata:
                        break

        sha256 = hashlib.sha256()
        with open(path, "rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                sha256.update(chunk)

        return {
            "status": "DOWNLOADED_VERIFIED",
            "product_id": product_id,
            "collection_id": collection_id,
            "path": path,
            "size_bytes": os.path.getsize(path),
            "sha256": sha256.hexdigest(),
            "entries": names,
            "metadata": metadata or {},
            "integrity": {
                "zip_magic": True,
                "crc_checked": True,
                "required_entries_present": True,
                "sha256": sha256.hexdigest(),
            },
            "provenance": f"ISRO / NRSC Bhoonidhi product {product_id} ({collection_id})",
        }

    @staticmethod
    def _parse_meta_text(text: str) -> Dict[str, Any]:
        result: Dict[str, Any] = {}
        for line in text.splitlines():
            if "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip()
            if key:
                result[key] = value
        return result

    def request_order(self, product_id: str, collection_id: str) -> Dict[str, Any]:
        """
        Report the Browse & Order path for an Online=N product.

        The public STAC gateway does not document an order-placement endpoint,
        so GeoPulse deliberately does not invent one. The farmer/admin must use
        the official portal workflow.
        """
        return {
            "status": "ORDER_REQUIRED",
            "product_id": product_id,
            "collection_id": collection_id,
            "download_available": False,
            "order_required": True,
            "portal_url": f"{BHOONIDHI_PORTAL_URL}/",
            "instructions": (
                "This product is catalogued but not held online (Online=N). "
                "Sign in to the Bhoonidhi portal, open Browse & Order, select the "
                "product, and submit the order. GeoPulse does not place orders or "
                "invent an order identifier."
            ),
            "provenance": "ISRO / NRSC Bhoonidhi Browse & Order workflow",
        }

    # ------------------------------------------------------------------
    # Index computation (only from real, supplied bands)
    # ------------------------------------------------------------------
    def calculate_agricultural_indices(
        self,
        product_metadata: Dict[str, Any],
        bands: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Compute NDVI/NDMI only when real band arrays are supplied.

        Without bands this returns NOT_COMPUTED with null indices. SAR products
        return NOT_IMPLEMENTED because no validated soil-moisture retrieval is
        available in GeoPulse.
        """
        sensor_type = product_metadata.get("sensor_type") or ""
        sensor = product_metadata.get("sensor") or ""
        if "SAR" in sensor_type.upper() or "SAR" in str(sensor).upper():
            return {
                "status": "NOT_IMPLEMENTED",
                "sensor_type": "SYNTHETIC_APERTURE_RADAR_C_BAND",
                "ndvi": None,
                "ndmi": None,
                "soil_moisture": None,
                "data_type": "UNAVAILABLE",
                "reason": "No validated SAR soil-moisture retrieval model is implemented; no value is fabricated.",
            }

        if not bands or not all(k in bands for k in ("red", "nir", "swir")):
            return {
                "status": "NOT_COMPUTED",
                "sensor_type": sensor_type or "OPTICAL_MULTISPECTRAL",
                "ndvi": None,
                "ndmi": None,
                "data_type": "UNAVAILABLE",
                "reason": "Raster bands were not downloaded/processed; no index is fabricated.",
            }

        import numpy as np

        red = np.asarray(bands["red"], dtype=np.float64)
        nir = np.asarray(bands["nir"], dtype=np.float64)
        swir = np.asarray(bands["swir"], dtype=np.float64)
        valid = (red > 0) & (nir > 0) & (swir > 0)
        if not valid.any():
            return {
                "status": "UNAVAILABLE",
                "ndvi": None,
                "ndmi": None,
                "data_type": "UNAVAILABLE",
                "reason": "No valid non-zero pixels inside the field polygon.",
            }

        red_v, nir_v, swir_v = red[valid], nir[valid], swir[valid]
        ndvi = (nir_v - red_v) / (nir_v + red_v)
        ndmi = (nir_v - swir_v) / (nir_v + swir_v)
        return {
            "status": "COMPUTED_FROM_DN",
            "sensor_type": sensor_type or "OPTICAL_MULTISPECTRAL",
            "ndvi": round(float(np.mean(ndvi)), 4),
            "ndmi": round(float(np.mean(ndmi)), 4),
            "valid_pixels": int(valid.sum()),
            "data_type": "MEASURED_FROM_DOWNLOADED_PIXELS",
            "radiometry": "DN_RATIO_UNCALIBRATED",
        }

    def query_eos04_soil_moisture(self, lat: float, lon: float) -> Dict[str, Any]:
        """
        Query the live Bhoonidhi STAC catalogue for EOS-04 SAR Level-3 Soil Moisture products.

        When a product is catalogued over the coordinates, its real scene metadata,
        500m resolution, DH polarization, and Level-3 status are reported.
        Because field-scale irrigation advice requires calibrated backscatter downscaled
        and coupled with the 10m FAO-56 hydrological water balance model, no uncalibrated
        soil-moisture value is fabricated.
        """
        catalogued_scene = None
        if self.is_configured:
            try:
                delta = 0.05
                scenes = self.search_products(
                    min_lon=lon - delta,
                    min_lat=lat - delta,
                    max_lon=lon + delta,
                    max_lat=lat + delta,
                    collection="EOS-04_SAR-MRS_SM",
                    limit=1,
                )
                if scenes:
                    catalogued_scene = scenes[0]
            except Exception as exc:
                logger.debug("EOS-04 SAR STAC search failed: %s", exc)

        if catalogued_scene:
            pid = catalogued_scene.get("product_id")
            acq = catalogued_scene.get("acquisition_time")
            return {
                "source": "ISRO EOS-04 / RISAT-1A SAR catalogue",
                "satellite": "EOS-04 (RISAT-1A)",
                "sensor": "C-band Synthetic Aperture Radar (SAR)",
                "frequency_ghz": 5.405,
                "polarization": "DH (Dual-Hybrid)",
                "product_type": "Level-3 Geo-coded Soil Moisture (STGCSMHTD)",
                "spatial_resolution_m": 500.0,
                "units": "m^3/m^3",
                "latitude": lat,
                "longitude": lon,
                "is_configured": self.is_configured,
                "is_authenticated": bool(self._access_token),
                "status": "NOT_IMPLEMENTED",
                "retrieval_status": "CATALOGUED_RETRIEVAL_REQUIRED",
                "product_id": pid,
                "acquisition_time": acq,
                "online": catalogued_scene.get("online"),
                "download_available": catalogued_scene.get("download_available"),
                "order_required": catalogued_scene.get("order_required"),
                "message": (
                    f"Found EOS-04 SAR Level-3 Soil Moisture product {pid} in Bhoonidhi catalogue "
                    f"(acquired {acq}). Collection EOS-04_SAR-MRS_SM provides 500m regional surface "
                    "moisture (1-5 cm depth) via C-band (5.405 GHz) Dual-Hybrid polarimetry. "
                    "Field-scale irrigation advice requires coupling regional SAR moisture with the "
                    "10m FAO-56 hydrological water balance engine. No uncalibrated moisture value is fabricated."
                ),
                "measured_value": None,
                "data_type": "UNAVAILABLE",
                "provenance": (
                    f"ISRO / NRSC Bhoonidhi EOS-04_SAR-MRS_SM product {pid}; "
                    "catalogued regional product, field-level downscaling required."
                ),
            }

        return {
            "source": "ISRO EOS-04 / RISAT-1A SAR catalogue",
            "satellite": "EOS-04 (RISAT-1A)",
            "sensor": "C-band Synthetic Aperture Radar (SAR)",
            "frequency_ghz": 5.405,
            "latitude": lat,
            "longitude": lon,
            "is_configured": self.is_configured,
            "is_authenticated": bool(self._access_token),
            "status": "NOT_IMPLEMENTED",
            "message": (
                "Radar SAR backscatter radiometric processing and a validated soil-moisture "
                "retrieval model are not implemented in GeoPulse. No SAR soil-moisture value "
                "is generated."
            ),
            "measured_value": None,
            "data_type": "UNAVAILABLE",
        }

    # ------------------------------------------------------------------
    # Status
    # ------------------------------------------------------------------
    def get_status(self) -> Dict[str, Any]:
        token = self.authenticate()
        return {
            "provider": "ISRO / NRSC Bhoonidhi",
            "portal_url": BHOONIDHI_PORTAL_URL,
            "api_base_url": self.base_url,
            "authentication_status": (
                "AUTHENTICATED" if token else ("NOT_CONFIGURED" if not self.is_configured else "AUTHENTICATION_FAILED")
            ),
            "is_configured": self.is_configured,
            "is_authenticated": bool(token),
            "tls_verification": self.verify_tls,
            "supported_collections": list(SUPPORTED_COLLECTIONS),
            "radar_processing_status": "NOT IMPLEMENTED (no validated SAR soil-moisture retrieval)",
            "optical_index_status": "AVAILABLE after verified Online=Y raster download (NDVI/NDMI from DN ratios)",
            "last_error": self._last_error,
            "auth_guidance": (
                "Set BHOONIDHI_USER_ID and BHOONIDHI_PASSWORD in backend/.env."
                if not self.is_configured
                else "Credentials are configured; the bearer token is cached and refreshed automatically."
            ),
        }
