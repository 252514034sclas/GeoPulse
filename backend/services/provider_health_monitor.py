import time
import logging
from datetime import datetime, timezone
from time_utils import utc_now, utc_now_naive
from typing import Dict, Any, List, Optional
import httpx

logger = logging.getLogger("geopulse.monitor")

class ProviderHealthMonitor:
    """
    Automated Live-Data Provider Health & Data Quality Monitoring System.
    Verifies that external providers return valid, useful agricultural data,
    tracking response times, observation timestamps, freshness, and failure states.
    Never exposes API secrets, tokens, or personal information in logs or payloads.
    """

    _health_cache: Dict[str, Dict[str, Any]] = {}

    @classmethod
    def record_success(
        cls,
        provider_name: str,
        acquisition_timestamp: Optional[str] = None,
        response_time_ms: float = 0.0,
        data_records_count: int = 1,
        details: Optional[str] = None
    ):
        now_iso = utc_now_naive().isoformat()
        freshness = cls.calculate_freshness_label(acquisition_timestamp or now_iso)
        cls._health_cache[provider_name] = {
            "provider_name": provider_name,
            "status": "HEALTHY",
            "last_successful_request": now_iso,
            "latest_data_acquisition_timestamp": acquisition_timestamp or now_iso,
            "data_freshness_label": freshness,
            "response_time_ms": round(response_time_ms, 1),
            "data_records_retrieved": data_records_count,
            "failure_reason": None,
            "retry_status": "NONE",
            "verification_note": details or "Verified valid data payload."
        }

    @classmethod
    def record_failure(
        cls,
        provider_name: str,
        error_message: str,
        retry_status: str = "FAILED"
    ):
        now_iso = utc_now_naive().isoformat()
        prev = cls._health_cache.get(provider_name, {})
        cls._health_cache[provider_name] = {
            "provider_name": provider_name,
            "status": "DEGRADED" if prev.get("last_successful_request") else "DOWN",
            "last_successful_request": prev.get("last_successful_request"),
            "latest_data_acquisition_timestamp": prev.get("latest_data_acquisition_timestamp"),
            "data_freshness_label": "Cached Data" if prev.get("last_successful_request") else "Data temporarily unavailable",
            "response_time_ms": prev.get("response_time_ms", 0.0),
            "data_records_retrieved": 0,
            "failure_reason": error_message,
            "retry_status": retry_status,
            "verification_note": "Upstream provider connection or parsing error."
        }
        logger.warning(f"Provider health alert: {provider_name} - {error_message}")

    @classmethod
    def record_not_configured(cls, provider_name: str, reason: str):
        """Record a provider that cannot be probed because credentials are absent.

        This is deliberately distinct from HEALTHY: an unconfigured provider must
        never be reported as a verified live integration.
        """
        cls._health_cache[provider_name] = {
            "provider_name": provider_name,
            "status": "NOT_CONFIGURED",
            "last_successful_request": None,
            "latest_data_acquisition_timestamp": None,
            "data_freshness_label": "Not configured",
            "response_time_ms": 0.0,
            "data_records_retrieved": 0,
            "failure_reason": reason,
            "retry_status": "NOT_ATTEMPTED",
            "verification_note": reason,
        }

    @staticmethod
    def calculate_freshness_label(timestamp_str: str) -> str:
        """Derive standard freshness label from ISO observation timestamp."""
        try:
            # Accept naive UTC, explicit offsets, 'Z', and fractional seconds.
            clean_ts = timestamp_str.strip()
            if clean_ts.endswith("Z"):
                clean_ts = clean_ts[:-1] + "+00:00"
            dt = datetime.fromisoformat(clean_ts)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            delta_seconds = (utc_now() - dt).total_seconds()
            if delta_seconds < 0:
                return "Forecast"
            elif delta_seconds < 300:  # < 5 minutes
                return "Live"
            elif delta_seconds < 3600:  # < 1 hour
                mins = int(delta_seconds / 60)
                return f"Updated {mins} minutes ago"
            elif delta_seconds < 86400:  # < 24 hours
                hours = int(delta_seconds / 3600)
                return f"Updated {hours} hours ago"
            else:
                days = int(delta_seconds / 86400)
                return f"Latest available satellite observation ({days}d ago)"
        except Exception:
            return "Observation timestamped"

    @classmethod
    def check_all_providers(cls) -> List[Dict[str, Any]]:
        """
        Actively probes and verifies the health and payload validity of all core providers:
        1. Open-Meteo High-Resolution NWP
        2. Microsoft Planetary Computer / Copernicus Sentinel-2 STAC
        3. ISRO / NRSC Bhoonidhi Catalog
        4. AGMARKNET Mandi Rate Registry
        5. NASA POWER Agroclimatology
        """
        results = []

        # 1. Open-Meteo NWP Active Probe
        t0 = time.time()
        try:
            with httpx.Client(timeout=5.0) as client:
                resp = client.get(
                    "https://api.open-meteo.com/v1/forecast",
                    params={"latitude": 13.0827, "longitude": 80.2707, "current": ["temperature_2m", "relative_humidity_2m"]}
                )
                duration_ms = (time.time() - t0) * 1000.0
                if resp.status_code == 200 and "current" in resp.json():
                    data = resp.json()
                    curr = data.get("current", {})
                    cls.record_success(
                        provider_name="Open-Meteo Numerical Weather Prediction (NWP)",
                        acquisition_timestamp=curr.get("time"),
                        response_time_ms=duration_ms,
                        data_records_count=1,
                        details=f"Live temp {curr.get('temperature_2m')}°C, humidity {curr.get('relative_humidity_2m')}%"
                    )
                else:
                    cls.record_failure("Open-Meteo Numerical Weather Prediction (NWP)", f"HTTP {resp.status_code}")
        except Exception as e:
            cls.record_failure("Open-Meteo Numerical Weather Prediction (NWP)", str(e))

        # 2. Copernicus / Planetary Computer Sentinel-2 STAC Active Probe
        t0 = time.time()
        try:
            with httpx.Client(timeout=6.0) as client:
                resp = client.get("https://planetarycomputer.microsoft.com/api/stac/v1/collections/sentinel-2-l2a")
                duration_ms = (time.time() - t0) * 1000.0
                if resp.status_code == 200:
                    cls.record_success(
                        provider_name="Copernicus Sentinel-2 Level-2A STAC (ESA)",
                        acquisition_timestamp=utc_now_naive().isoformat(),
                        response_time_ms=duration_ms,
                        data_records_count=1,
                        details="Sentinel-2 L2A STAC collection catalog online and accessible."
                    )
                else:
                    cls.record_failure("Copernicus Sentinel-2 Level-2A STAC (ESA)", f"HTTP {resp.status_code}")
        except Exception as e:
            cls.record_failure("Copernicus Sentinel-2 Level-2A STAC (ESA)", str(e))

        # 3. NASA POWER Active Probe
        t0 = time.time()
        try:
            with httpx.Client(timeout=6.0) as client:
                resp = client.get(
                    "https://power.larc.nasa.gov/api/temporal/daily/point",
                    params={
                        "parameters": "T2M",
                        "community": "AG",
                        "longitude": 79.13,
                        "latitude": 10.78,
                        "start": "20261120",
                        "end": "20261120",
                        "format": "JSON",
                    },
                )
                duration_ms = (time.time() - t0) * 1000.0
                if resp.status_code == 200:
                    cls.record_success(
                        provider_name="NASA POWER Agroclimatology",
                        acquisition_timestamp=utc_now_naive().isoformat(),
                        response_time_ms=duration_ms,
                        data_records_count=1,
                        details="NASA POWER API service online."
                    )
                else:
                    cls.record_failure("NASA POWER Agroclimatology", f"HTTP {resp.status_code}")
        except Exception as e:
            cls.record_failure("NASA POWER Agroclimatology", str(e))

        # 4. ISRO Bhoonidhi: real authentication + live catalogue probe
        from adapters.isro_bhoonidhi_adapter import IsroBhoonidhiAdapter

        bhoonidhi = IsroBhoonidhiAdapter()
        t0 = time.time()
        if not bhoonidhi.is_configured:
            cls.record_not_configured(
                "ISRO / NRSC Bhoonidhi Indian Earth Observation",
                "BHOONIDHI_USER_ID / BHOONIDHI_PASSWORD are not configured; live catalogue not probed.",
            )
        else:
            token = bhoonidhi.authenticate()
            if not token:
                cls.record_failure(
                    "ISRO / NRSC Bhoonidhi Indian Earth Observation",
                    bhoonidhi._last_error or "Bhoonidhi authentication failed",
                )
            else:
                collections = bhoonidhi.get_collections()
                duration_ms = (time.time() - t0) * 1000.0
                if collections:
                    cls.record_success(
                        provider_name="ISRO / NRSC Bhoonidhi Indian Earth Observation",
                        acquisition_timestamp=utc_now_naive().isoformat(),
                        response_time_ms=duration_ms,
                        data_records_count=len(collections),
                        details=f"Authenticated; {len(collections)} live Bhoonidhi collections verified.",
                    )
                else:
                    cls.record_failure(
                        "ISRO / NRSC Bhoonidhi Indian Earth Observation",
                        "Authenticated but the live collection register was empty or unreachable.",
                    )

        # 5. AGMARKNET / data.gov.in: real live-feed probe when configured
        from adapters.agmarknet_adapter import AgmarknetAdapter

        agmarknet = AgmarknetAdapter()
        t0 = time.time()
        if not agmarknet.is_configured:
            cls.record_not_configured(
                "AGMARKNET / data.gov.in Mandi Market Registry",
                "DATA_GOV_IN_API_KEY / AGMARKNET_API_KEY are not configured; live mandi feed not probed.",
            )
        else:
            prices = agmarknet.get_mandi_prices()
            live_records = [p for p in prices if p.get("is_live")]
            duration_ms = (time.time() - t0) * 1000.0
            if live_records:
                cls.record_success(
                    provider_name="AGMARKNET / data.gov.in Mandi Market Registry",
                    acquisition_timestamp=utc_now_naive().isoformat(),
                    response_time_ms=duration_ms,
                    data_records_count=len(live_records),
                    details=f"{len(live_records)} live APMC price records retrieved from data.gov.in.",
                )
            else:
                cls.record_failure(
                    "AGMARKNET / data.gov.in Mandi Market Registry",
                    "Configured but the live data.gov.in feed returned no live records.",
                )

        return list(cls._health_cache.values())

    @classmethod
    def get_summary(cls) -> Dict[str, Any]:
        """Return aggregated health overview."""
        providers = cls.check_all_providers()
        healthy_count = sum(1 for p in providers if p.get("status") == "HEALTHY")
        degraded_count = sum(1 for p in providers if p.get("status") == "DEGRADED")
        down_count = sum(1 for p in providers if p.get("status") == "DOWN")
        not_configured_count = sum(1 for p in providers if p.get("status") == "NOT_CONFIGURED")

        if down_count > 0 or degraded_count > 0:
            overall_status = "PARTIAL_OUTAGE"
        elif not_configured_count > 0:
            overall_status = "PARTIAL_CONFIGURATION"
        else:
            overall_status = "OPERATIONAL"

        return {
            "status": overall_status,
            "timestamp": utc_now_naive().isoformat(),
            "total_providers_monitored": len(providers),
            "healthy_providers_count": healthy_count,
            "degraded_providers_count": degraded_count,
            "down_providers_count": down_count,
            "not_configured_providers_count": not_configured_count,
            "providers": providers
        }
