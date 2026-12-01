import os
import httpx
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional, List
from services.provider_health_monitor import ProviderHealthMonitor

OPEN_METEO_BASE_URL = os.getenv("OPEN_METEO_BASE_URL", "https://api.open-meteo.com/v1/forecast")
OPEN_METEO_ARCHIVE_URL = os.getenv("OPEN_METEO_ARCHIVE_URL", "https://archive-api.open-meteo.com/v1/archive")
OPEN_METEO_TIMEZONE = os.getenv("OPEN_METEO_TIMEZONE", "Asia/Kolkata")

# WMO Weather Interpretation Codes (WW) with bilingual descriptions
WMO_WEATHER_CODES = {
    0: {"en": "Clear Sky", "ta": "தெளிவான வானம்"},
    1: {"en": "Mainly Clear", "ta": "பெரும்பாலும் தெளிவான வானம்"},
    2: {"en": "Partly Cloudy", "ta": "பகுதி மேகமூட்டம்"},
    3: {"en": "Overcast", "ta": "முழு மேகமூட்டம்"},
    45: {"en": "Foggy", "ta": "மூடுபனி"},
    48: {"en": "Depositing Rime Fog", "ta": "பனி மூட்டம்"},
    51: {"en": "Light Drizzle", "ta": "லேசான தூறல்"},
    53: {"en": "Moderate Drizzle", "ta": "மிதமான தூறல்"},
    55: {"en": "Dense Drizzle", "ta": "அடர்ந்த தூறல்"},
    61: {"en": "Slight Rain", "ta": "லேசான மழை"},
    63: {"en": "Moderate Rain", "ta": "மிதமான மழை"},
    65: {"en": "Heavy Rain", "ta": "கனமழை"},
    71: {"en": "Slight Snow Fall", "ta": "லேசான பனிப்பொழிவு"},
    73: {"en": "Moderate Snow Fall", "ta": "மிதமான பனிப்பொழிவு"},
    75: {"en": "Heavy Snow Fall", "ta": "கடும் பனிப்பொழிவு"},
    80: {"en": "Slight Rain Showers", "ta": "லேசான மழை பொழிவு"},
    81: {"en": "Moderate Rain Showers", "ta": "மிதமான மழை பொழிவு"},
    82: {"en": "Violent Rain Showers", "ta": "தீவிர மழை பொழிவு"},
    95: {"en": "Thunderstorm", "ta": "இடியுடன் கூடிய மழை"},
    96: {"en": "Thunderstorm with Slight Hail", "ta": "ஆலங்கட்டி இடிமழை"},
    99: {"en": "Thunderstorm with Heavy Hail", "ta": "தீவிர ஆலங்கட்டி இடிமழை"}
}


def validate_coordinates(latitude: Any, longitude: Any) -> bool:
    """Validate that coordinates are numeric and within standard WGS84 bounds."""
    if latitude is None or longitude is None:
        return False
    try:
        lat_f = float(latitude)
        lon_f = float(longitude)
    except (ValueError, TypeError):
        return False
    return (-90.0 <= lat_f <= 90.0) and (-180.0 <= lon_f <= 180.0)


def get_weather_condition_text(code: Optional[int]) -> tuple:
    """Return bilingual (English, Tamil) description for a WMO weather interpretation code."""
    if code is None or code not in WMO_WEATHER_CODES:
        return ("Unknown / Partly Cloudy", "பகுதி மேகமூட்டம்")
    entry = WMO_WEATHER_CODES[code]
    return (entry["en"], entry["ta"])


def _to_float(value: Any) -> Optional[float]:
    """Convert a provider value to float, preserving genuine gaps as None (never invent a value)."""
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _first_number(series: Any) -> Optional[float]:
    """Return the first numeric entry of a provider series, or None when absent."""
    if not isinstance(series, list):
        return None
    for value in series:
        number = _to_float(value)
        if number is not None:
            return number
    return None


def _sum_numbers(series: Any, limit: int) -> Optional[float]:
    """Sum the first ``limit`` numeric entries; return None when the series has no data."""
    if not isinstance(series, list) or not series:
        return None
    values = [v for v in (_to_float(item) for item in series[:limit]) if v is not None]
    return round(sum(values), 1) if values else None


class OpenMeteoAdapter:
    """
    Live Adapter for Open-Meteo High-Resolution Numerical Weather Prediction (NWP) API.
    Retrieves atmospheric, land-surface, and agricultural meteorological parameters.
    Enforces strict coordinate validation, provenance attribution, cache management, and failure isolation.
    Model output: ECMWF IFS / DWD ICON. Never mislabels forecast models as in-situ sensor measurements.

    This adapter never substitutes a plausible constant for a missing measurement. If the
    upstream API omits a variable, the corresponding field is ``None`` and the caller must
    present it as unavailable rather than fabricating a value.
    """

    # Persistent in-memory cache for last verified live observation per coordinate pair
    _verified_cache: Dict[str, Dict[str, Any]] = {}

    @classmethod
    def _invalid_coordinates(cls, message: str) -> Dict[str, Any]:
        return {
            "status": "INVALID_COORDINATES",
            "error": message,
            "is_live": False,
            "is_cached": False,
            "temperature_c": None,
        }

    @classmethod
    def get_forecast(cls, latitude: float, longitude: float) -> Dict[str, Any]:
        """
        Fetch live meteorological conditions and forecast indicators for exact field coordinates.
        Coordinates must be in standard WGS84 bounds: lat in [-90.0, 90.0], lon in [-180.0, 180.0].

        The request uses the keyless Open-Meteo forecast endpoint and asks for ``current``,
        ``hourly``, and ``daily`` blocks together with agricultural variables
        (FAO-56 reference evapotranspiration and modelled soil moisture).
        """
        # 1. Coordinate Validation
        if latitude is None or longitude is None:
            return cls._invalid_coordinates("Coordinates cannot be None.")

        try:
            lat_f = float(latitude)
            lon_f = float(longitude)
        except (ValueError, TypeError):
            return cls._invalid_coordinates(
                f"Coordinates must be numeric: lat={latitude}, lon={longitude}"
            )

        if not (-90.0 <= lat_f <= 90.0) or not (-180.0 <= lon_f <= 180.0):
            return cls._invalid_coordinates(
                f"Coordinates out of bounds: lat={lat_f}, lon={lon_f}. "
                "Range: lat [-90, 90], lon [-180, 180]."
            )

        coord_key = f"{round(lat_f, 3)},{round(lon_f, 3)}"

        params = {
            "latitude": lat_f,
            "longitude": lon_f,
            "current": [
                "temperature_2m",
                "apparent_temperature",
                "relative_humidity_2m",
                "precipitation",
                "rain",
                "weather_code",
                "cloud_cover",
                "wind_speed_10m",
                "wind_direction_10m",
                "wind_gusts_10m"
            ],
            "hourly": [
                "temperature_2m",
                "apparent_temperature",
                "precipitation_probability",
                "precipitation",
                "wind_speed_10m",
                "wind_gusts_10m",
                "cloud_cover",
                "uv_index",
                "weather_code",
                "et0_fao_evapotranspiration",
                "soil_moisture_0_to_7cm",
                "soil_moisture_7_to_28cm"
            ],
            "daily": [
                "temperature_2m_max",
                "temperature_2m_min",
                "apparent_temperature_max",
                "apparent_temperature_min",
                "precipitation_sum",
                "precipitation_probability_max",
                "wind_speed_10m_max",
                "wind_gusts_10m_max",
                "uv_index_max",
                "weather_code",
                "et0_fao_evapotranspiration"
            ],
            "timezone": OPEN_METEO_TIMEZONE,
            "forecast_days": 7
        }

        try:
            with httpx.Client(timeout=8.0) as client:
                resp = client.get(OPEN_METEO_BASE_URL, params=params)
                if resp.status_code == 200:
                    data = resp.json()
                    curr = data.get("current") or {}
                    daily = data.get("daily") or {}
                    hourly = data.get("hourly") or {}

                    temp_c = _to_float(curr.get("temperature_2m"))
                    if temp_c is None:
                        # A 200 response without a current temperature is not usable data.
                        ProviderHealthMonitor.record_failure(
                            "Open-Meteo NWP", "HTTP 200 but current temperature_2m missing"
                        )
                    else:
                        # Compute 24h and 48h expected rainfall accumulation (None when absent)
                        hourly_precip = hourly.get("precipitation") or []
                        rain_next_24h = _sum_numbers(hourly_precip, 24)
                        rain_next_48h = _sum_numbers(hourly_precip, 48)

                        et0_today = _first_number(daily.get("et0_fao_evapotranspiration"))
                        pop_today = _first_number(daily.get("precipitation_probability_max"))

                        obs_time_raw = curr.get("time") or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M")
                        utc_offset_sec = int(data.get("utc_offset_seconds") or 0)
                        tz_name = data.get("timezone") or OPEN_METEO_TIMEZONE

                        # Format ISO timestamp with explicit timezone offset (+05:30)
                        offset_hours = utc_offset_sec // 3600
                        offset_mins = abs(utc_offset_sec % 3600) // 60
                        tz_sign = "+" if utc_offset_sec >= 0 else "-"
                        tz_offset_str = f"{tz_sign}{abs(offset_hours):02d}:{offset_mins:02d}"
                        obs_time_iso = (
                            f"{obs_time_raw}:00{tz_offset_str}"
                            if len(obs_time_raw) == 16
                            else f"{obs_time_raw}{tz_offset_str}"
                        )

                        topsoil_sm = _first_number(hourly.get("soil_moisture_0_to_7cm"))
                        subsurface_sm = _first_number(hourly.get("soil_moisture_7_to_28cm"))

                        weather_code = curr.get("weather_code")
                        weather_code = int(weather_code) if weather_code is not None else None
                        condition_en, condition_ta = get_weather_condition_text(weather_code)

                        apparent_temp_c = _to_float(curr.get("apparent_temperature"))
                        wind_speed = _to_float(curr.get("wind_speed_10m"))
                        wind_gusts = _to_float(curr.get("wind_gusts_10m"))

                        # Build hourly forecast preview (next 24 hours)
                        hourly_times = hourly.get("time") or []
                        hourly_temps = hourly.get("temperature_2m") or []
                        hourly_pops = hourly.get("precipitation_probability") or []
                        hourly_winds = hourly.get("wind_speed_10m") or []
                        hourly_codes = hourly.get("weather_code") or []

                        hourly_list = []
                        for i in range(min(len(hourly_times), 24)):
                            c_code = hourly_codes[i] if i < len(hourly_codes) else None
                            w_sub = WMO_WEATHER_CODES.get(c_code, {"en": "Unknown", "ta": "தெரியவில்லை"})
                            hourly_list.append({
                                "time": hourly_times[i],
                                "temperature_c": _to_float(hourly_temps[i]) if i < len(hourly_temps) else None,
                                "precipitation_mm": _to_float(hourly_precip[i]) if i < len(hourly_precip) else None,
                                "precipitation_prob_pct": _to_float(hourly_pops[i]) if i < len(hourly_pops) else None,
                                "wind_speed_kmh": _to_float(hourly_winds[i]) if i < len(hourly_winds) else None,
                                "condition_text": w_sub["en"],
                                "condition_text_ta": w_sub["ta"]
                            })

                        # Build 7-day daily forecast summary
                        daily_dates = daily.get("time") or []
                        daily_maxs = daily.get("temperature_2m_max") or []
                        daily_mins = daily.get("temperature_2m_min") or []
                        daily_precips = daily.get("precipitation_sum") or []
                        daily_pops = daily.get("precipitation_probability_max") or []
                        daily_codes = daily.get("weather_code") or []

                        daily_list = []
                        for j in range(len(daily_dates)):
                            d_code = daily_codes[j] if j < len(daily_codes) else None
                            d_sub = WMO_WEATHER_CODES.get(d_code, {"en": "Unknown", "ta": "தெரியவில்லை"})
                            daily_list.append({
                                "date": daily_dates[j],
                                "temp_max_c": _to_float(daily_maxs[j]) if j < len(daily_maxs) else None,
                                "temp_min_c": _to_float(daily_mins[j]) if j < len(daily_mins) else None,
                                "precipitation_sum_mm": _to_float(daily_precips[j]) if j < len(daily_precips) else None,
                                "precipitation_probability_pct": _to_float(daily_pops[j]) if j < len(daily_pops) else None,
                                "condition_text": d_sub["en"],
                                "condition_text_ta": d_sub["ta"]
                            })

                        verified_record = {
                            "status": "LIVE_SUCCESS",
                            "provider": "Open-Meteo High-Resolution Numerical Weather Prediction (NWP)",
                            "attribution": "Weather data by Open-Meteo.com under CC BY 4.0",
                            "latitude": lat_f,
                            "longitude": lon_f,
                            "timestamp": obs_time_iso,
                            "timestamp_raw_local": obs_time_raw,
                            "timezone": tz_name,
                            "utc_offset_seconds": utc_offset_sec,
                            "data_freshness_label": ProviderHealthMonitor.calculate_freshness_label(obs_time_raw),
                            "temperature_c": temp_c,
                            "apparent_temperature_c": apparent_temp_c,
                            "temp_min_c": _first_number(daily.get("temperature_2m_min")),
                            "temp_max_c": _first_number(daily.get("temperature_2m_max")),
                            "humidity_percent": _to_float(curr.get("relative_humidity_2m")),
                            "precipitation_mm": _to_float(curr.get("precipitation")),
                            "rain_next_24h_mm": rain_next_24h,
                            "rain_next_48h_mm": rain_next_48h,
                            "precipitation_probability_pct": pop_today,
                            "wind_speed_kmh": wind_speed,
                            "wind_direction_deg": _to_float(curr.get("wind_direction_10m")),
                            "wind_gusts_kmh": wind_gusts,
                            "cloud_cover_pct": _to_float(curr.get("cloud_cover")),
                            "uv_index": _first_number(daily.get("uv_index_max")),
                            "weather_code": weather_code,
                            "condition_text": condition_en,
                            "condition_text_ta": condition_ta,
                            "et0_fao_evapotranspiration_mm": round(et0_today, 2) if et0_today is not None else None,
                            "soil_moisture_topsoil_0_7cm_m3m3": topsoil_sm,
                            "soil_moisture_subsurface_7_28cm_m3m3": subsurface_sm,
                            "soil_moisture_topsoil": topsoil_sm,
                            "soil_moisture_rootzone": subsurface_sm,
                            "soil_moisture_measurement_type": "NWP_LAND_SURFACE_MODELLED",
                            "soil_moisture_scientific_provenance": "ECMWF HTESSEL land-surface model via Open-Meteo (volumetric m³/m³; not an in-situ probe measurement)",
                            "data_provenance": "Forecast model output from ECMWF IFS / DWD ICON; not an in-situ physical weather station observation",
                            "is_live": True,
                            "is_cached": False,
                            "is_model_forecast": True,
                            "is_in_situ_observed": False,
                            "cached_at": datetime.now(timezone.utc).isoformat(),
                            "hourly_forecast": hourly_list,
                            "daily_forecast": daily_list
                        }
                        cls._verified_cache[coord_key] = verified_record
                        ProviderHealthMonitor.record_success("Open-Meteo NWP", acquisition_timestamp=obs_time_iso)
                        return verified_record
                else:
                    ProviderHealthMonitor.record_failure("Open-Meteo NWP", f"HTTP {resp.status_code}")
        except Exception as e:
            ProviderHealthMonitor.record_failure("Open-Meteo NWP", str(e))

        # 2. Cache Inspection: Check for genuine cached result from previous successful request
        if coord_key in cls._verified_cache:
            cached = cls._verified_cache[coord_key].copy()
            # Calculate cache staleness
            cached_at_str = cached.get("cached_at", "")
            is_stale = False
            if cached_at_str:
                try:
                    c_dt = datetime.fromisoformat(cached_at_str)
                    if c_dt.tzinfo is None:
                        c_dt = c_dt.replace(tzinfo=timezone.utc)
                    age_seconds = (datetime.now(timezone.utc) - c_dt).total_seconds()
                    if age_seconds > 86400:  # > 24 hours
                        is_stale = True
                except Exception:
                    pass

            cached["status"] = "CACHED_PREVIOUS_OBSERVATION"
            cached["is_live"] = False
            cached["is_cached"] = True
            cached["is_stale"] = is_stale
            if is_stale:
                cached["data_freshness_label"] = "Expired cache (>24h old - re-verifying upstream)"
            else:
                cached["data_freshness_label"] = "Cached data (Upstream server unreachable)"
            return cached

        # 3. If no verified observation exists, return unavailable state with clear error
        return {
            "status": "UNAVAILABLE",
            "provider": "Open-Meteo High-Resolution NWP",
            "attribution": "Open-Meteo API unreachable",
            "latitude": lat_f,
            "longitude": lon_f,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data_freshness_label": "Data temporarily unavailable",
            "temperature_c": None,
            "apparent_temperature_c": None,
            "temp_min_c": None,
            "temp_max_c": None,
            "humidity_percent": None,
            "precipitation_mm": None,
            "rain_next_24h_mm": None,
            "rain_next_48h_mm": None,
            "precipitation_probability_pct": None,
            "wind_speed_kmh": None,
            "wind_direction_deg": None,
            "wind_gusts_kmh": None,
            "cloud_cover_pct": None,
            "uv_index": None,
            "weather_code": None,
            "condition_text": "Unavailable",
            "condition_text_ta": "தற்காலிகமாக கிடைக்கவில்லை",
            "et0_fao_evapotranspiration_mm": None,
            "soil_moisture_topsoil": None,
            "soil_moisture_rootzone": None,
            "is_live": False,
            "is_cached": False,
            "is_model_forecast": True,
            "is_in_situ_observed": False,
            "hourly_forecast": [],
            "daily_forecast": [],
            "error_note": "Upstream weather server unreachable and no cached observation exists for these coordinates."
        }

    @classmethod
    def get_historical(cls, latitude: float, longitude: float, days_back: int = 7) -> Dict[str, Any]:
        """
        Retrieve real historical daily/hourly weather from the keyless Open-Meteo Archive API.

        The archive is ERA5 / ERA5-Land reanalysis (not a forecast and not an in-situ station
        measurement). It is fetched for the exact field coordinates. Missing values are kept
        as ``None``; no value is invented when the archive has no observation.
        """
        if not validate_coordinates(latitude, longitude):
            return {
                "status": "INVALID_COORDINATES",
                "error": "Historical weather requires valid WGS84 coordinates.",
                "is_live": False,
                "daily": [],
                "hourly": [],
            }

        lat_f = float(latitude)
        lon_f = float(longitude)
        try:
            days = int(days_back)
        except (TypeError, ValueError):
            days = 7
        days = max(1, min(days, 92))

        end_date = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d")
        start_date = (
            datetime.strptime(end_date, "%Y-%m-%d") - timedelta(days=days - 1)
        ).strftime("%Y-%m-%d")

        params = {
            "latitude": lat_f,
            "longitude": lon_f,
            "start_date": start_date,
            "end_date": end_date,
            "daily": [
                "temperature_2m_max",
                "temperature_2m_min",
                "precipitation_sum",
                "precipitation_probability_max",
                "et0_fao_evapotranspiration",
                "uv_index_max",
                "weather_code",
            ],
            "hourly": [
                "temperature_2m",
                "relative_humidity_2m",
                "precipitation",
                "soil_moisture_0_to_7cm",
                "soil_moisture_7_to_28cm",
            ],
            "timezone": OPEN_METEO_TIMEZONE,
        }

        try:
            with httpx.Client(timeout=12.0) as client:
                resp = client.get(OPEN_METEO_ARCHIVE_URL, params=params)
                if resp.status_code != 200:
                    ProviderHealthMonitor.record_failure(
                        "Open-Meteo Archive (ERA5)", f"HTTP {resp.status_code}"
                    )
                    return {
                        "status": "UNAVAILABLE",
                        "provider": "Open-Meteo Archive API (ERA5 reanalysis)",
                        "latitude": lat_f,
                        "longitude": lon_f,
                        "start_date": start_date,
                        "end_date": end_date,
                        "daily": [],
                        "hourly": [],
                        "is_live": False,
                        "error_note": f"Open-Meteo Archive returned HTTP {resp.status_code}.",
                    }

                data = resp.json()
                daily = data.get("daily") or {}
                hourly = data.get("hourly") or {}

                daily_dates = daily.get("time") or []
                daily_codes = daily.get("weather_code") or []
                daily_list = []
                for j in range(len(daily_dates)):
                    code = daily_codes[j] if j < len(daily_codes) else None
                    cond_en, cond_ta = get_weather_condition_text(code)
                    daily_list.append({
                        "date": daily_dates[j],
                        "temp_max_c": _to_float(daily.get("temperature_2m_max", [])[j]) if daily.get("temperature_2m_max") and j < len(daily["temperature_2m_max"]) else None,
                        "temp_min_c": _to_float(daily.get("temperature_2m_min", [])[j]) if daily.get("temperature_2m_min") and j < len(daily["temperature_2m_min"]) else None,
                        "precipitation_sum_mm": _to_float(daily.get("precipitation_sum", [])[j]) if daily.get("precipitation_sum") and j < len(daily["precipitation_sum"]) else None,
                        "precipitation_probability_pct": _to_float(daily.get("precipitation_probability_max", [])[j]) if daily.get("precipitation_probability_max") and j < len(daily["precipitation_probability_max"]) else None,
                        "et0_fao_evapotranspiration_mm": _to_float(daily.get("et0_fao_evapotranspiration", [])[j]) if daily.get("et0_fao_evapotranspiration") and j < len(daily["et0_fao_evapotranspiration"]) else None,
                        "uv_index_max": _to_float(daily.get("uv_index_max", [])[j]) if daily.get("uv_index_max") and j < len(daily["uv_index_max"]) else None,
                        "weather_code": int(code) if code is not None else None,
                        "condition_text": cond_en,
                        "condition_text_ta": cond_ta,
                    })

                hourly_times = hourly.get("time") or []
                hourly_list = []
                for k in range(len(hourly_times)):
                    hourly_list.append({
                        "time": hourly_times[k],
                        "temperature_c": _to_float(hourly.get("temperature_2m", [])[k]) if hourly.get("temperature_2m") and k < len(hourly["temperature_2m"]) else None,
                        "humidity_percent": _to_float(hourly.get("relative_humidity_2m", [])[k]) if hourly.get("relative_humidity_2m") and k < len(hourly["relative_humidity_2m"]) else None,
                        "precipitation_mm": _to_float(hourly.get("precipitation", [])[k]) if hourly.get("precipitation") and k < len(hourly["precipitation"]) else None,
                        "soil_moisture_0_7cm_m3m3": _to_float(hourly.get("soil_moisture_0_to_7cm", [])[k]) if hourly.get("soil_moisture_0_to_7cm") and k < len(hourly["soil_moisture_0_to_7cm"]) else None,
                        "soil_moisture_7_28cm_m3m3": _to_float(hourly.get("soil_moisture_7_to_28cm", [])[k]) if hourly.get("soil_moisture_7_to_28cm") and k < len(hourly["soil_moisture_7_to_28cm"]) else None,
                    })

                ProviderHealthMonitor.record_success(
                    "Open-Meteo Archive (ERA5)",
                    acquisition_timestamp=datetime.now(timezone.utc).isoformat(),
                    data_records_count=len(daily_list),
                )
                return {
                    "status": "LIVE_SUCCESS",
                    "provider": "Open-Meteo Archive API (ERA5 / ERA5-Land reanalysis)",
                    "attribution": "Historical weather data by Open-Meteo.com under CC BY 4.0",
                    "latitude": lat_f,
                    "longitude": lon_f,
                    "timezone": data.get("timezone") or OPEN_METEO_TIMEZONE,
                    "start_date": start_date,
                    "end_date": end_date,
                    "data_provenance": "ERA5 / ERA5-Land reanalysis; not an in-situ weather station measurement",
                    "is_live": True,
                    "is_model_forecast": False,
                    "is_reanalysis": True,
                    "is_in_situ_observed": False,
                    "daily": daily_list,
                    "hourly": hourly_list,
                }
        except Exception as e:
            ProviderHealthMonitor.record_failure("Open-Meteo Archive (ERA5)", str(e))
            return {
                "status": "UNAVAILABLE",
                "provider": "Open-Meteo Archive API (ERA5 reanalysis)",
                "latitude": lat_f,
                "longitude": lon_f,
                "start_date": start_date,
                "end_date": end_date,
                "daily": [],
                "hourly": [],
                "is_live": False,
                "error_note": f"Open-Meteo Archive request failed: {e}",
            }
