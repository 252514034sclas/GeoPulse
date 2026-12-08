"""
Reusable Open-Meteo ERA5 Historical Archive ingestion pipeline.
Fetches genuine multi-year daily hydrology/weather and hourly morning spray meteorology
across real Indian agro-climatic hubs with ReadTimeout + 429 retry and raw JSON caching.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Dict, List

import pandas as pd
import requests

from ml.config import INDIAN_AGRI_HUBS, RAW_DATA_DIR

OM_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
OM_DAILY_VARS = [
    "temperature_2m_max",
    "temperature_2m_min",
    "temperature_2m_mean",
    "relative_humidity_2m_mean",
    "precipitation_sum",
    "rain_sum",
    "et0_fao_evapotranspiration",
    "wind_speed_10m_max",
    "wind_gusts_10m_max",
    "shortwave_radiation_sum",
    "vapour_pressure_deficit_max",
    "soil_moisture_0_to_7cm_mean",
    "soil_moisture_7_to_28cm_mean",
]


def _get_with_backoff(url: str, params: Dict, timeout: int = 90, max_retries: int = 5) -> Dict:
    wait = 6.0
    for attempt in range(max_retries):
        try:
            resp = requests.get(url, params=params, timeout=timeout)
            if resp.status_code == 200:
                return resp.json()
            if resp.status_code == 429 or resp.status_code >= 500:
                retry_after = resp.headers.get("Retry-After")
                sleep_s = float(retry_after) if retry_after and retry_after.isdigit() else wait
                print(f"Open-Meteo HTTP {resp.status_code}, backing off {sleep_s:.1f}s (attempt {attempt + 1}/{max_retries})")
                time.sleep(sleep_s)
                wait = min(wait * 1.6, 30.0)
                continue
            resp.raise_for_status()
        except requests.exceptions.RequestException as exc:
            print(f"Open-Meteo request exception ({exc}), retrying in {wait:.1f}s ({attempt + 1}/{max_retries})")
            time.sleep(wait)
            wait = min(wait * 1.5, 30.0)
    raise RuntimeError(f"Open-Meteo failed after {max_retries} attempts.")


def ingest_daily_era5(
    hubs: List[Dict] | None = None,
    start_date: str = "2020-01-01",
    end_date: str = "2026-12-01",
    out_dir: Path | None = None,
) -> Path:
    hubs = hubs or INDIAN_AGRI_HUBS
    out_dir = out_dir or (RAW_DATA_DIR / "open_meteo")
    out_dir.mkdir(parents=True, exist_ok=True)
    frames: List[pd.DataFrame] = []

    for hub in hubs:
        raw_json_path = out_dir / f"era5_daily_{hub['hub_id']}.json"
        if raw_json_path.exists():
            payload = json.loads(raw_json_path.read_text(encoding="utf-8"))
        else:
            params = {
                "latitude": hub["lat"],
                "longitude": hub["lon"],
                "start_date": start_date,
                "end_date": end_date,
                "daily": ",".join(OM_DAILY_VARS),
                "timezone": "Asia/Kolkata",
            }
            payload = _get_with_backoff(OM_ARCHIVE_URL, params=params, timeout=90)
            raw_json_path.write_text(json.dumps(payload), encoding="utf-8")
            time.sleep(2.5)

        daily = payload.get("daily", {})
        df = pd.DataFrame(daily)
        if df.empty:
            continue
        df["hub_id"] = hub["hub_id"]
        df["hub_name"] = hub["name"]
        df["state"] = hub["state"]
        df["latitude"] = hub["lat"]
        df["longitude"] = hub["lon"]
        frames.append(df)

    combined = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    csv_out = out_dir / "era5_daily_all_hubs.csv"
    combined.to_csv(csv_out, index=False)
    return csv_out


def ingest_hourly_spray_era5(
    hubs: List[Dict] | None = None,
    out_dir: Path | None = None,
) -> Path:
    """Ingest hourly ERA5 in 2-year chunks across Tamil Nadu hubs for morning spray observations."""
    hubs = hubs or [h for h in INDIAN_AGRI_HUBS if h["state"] == "Tamil Nadu"][:4]
    chunks = [("2023-01-01", "2024-12-31"), ("2025-01-01", "2026-12-01")]
    out_dir = out_dir or (RAW_DATA_DIR / "open_meteo")
    out_dir.mkdir(parents=True, exist_ok=True)
    frames: List[pd.DataFrame] = []

    for hub in hubs:
        for yr_idx, (sd, ed) in enumerate(chunks):
            raw_json_path = out_dir / f"era5_hourly_{hub['hub_id']}_{yr_idx}.json"
            if raw_json_path.exists():
                payload = json.loads(raw_json_path.read_text(encoding="utf-8"))
            else:
                params = {
                    "latitude": hub["lat"],
                    "longitude": hub["lon"],
                    "start_date": sd,
                    "end_date": ed,
                    "hourly": ",".join(
                        [
                            "temperature_2m",
                            "relative_humidity_2m",
                            "precipitation",
                            "wind_speed_10m",
                            "wind_gusts_10m",
                            "vapour_pressure_deficit",
                            "soil_moisture_0_to_7cm",
                        ]
                    ),
                    "timezone": "Asia/Kolkata",
                }
                payload = _get_with_backoff(OM_ARCHIVE_URL, params=params, timeout=90)
                raw_json_path.write_text(json.dumps(payload), encoding="utf-8")
                time.sleep(2.5)

            hourly = payload.get("hourly", {})
            df = pd.DataFrame(hourly)
            if df.empty:
                continue
            df["hub_id"] = hub["hub_id"]
            df["state"] = hub["state"]
            df["latitude"] = hub["lat"]
            df["longitude"] = hub["lon"]
            frames.append(df)

    combined = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    csv_out = out_dir / "era5_hourly_tn_hubs.csv"
    combined.to_csv(csv_out, index=False)
    return csv_out


if __name__ == "__main__":
    p1 = ingest_daily_era5()
    df1 = pd.read_csv(p1)
    print(f"DAILY ERA5 SAVED: {p1} shape={df1.shape}")
    p2 = ingest_hourly_spray_era5()
    df2 = pd.read_csv(p2)
    print(f"HOURLY ERA5 SAVED: {p2} shape={df2.shape}")
