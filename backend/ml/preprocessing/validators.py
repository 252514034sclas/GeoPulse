"""
Data validation, physical plausibility enforcement, leakage detection, and quality-audit reporting
for GeoPulse ML datasets. Rejects invalid, duplicate, out-of-bounds, or leaky records explicitly.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from ml.config import PHYSICAL_BOUNDS


@dataclass
class DatasetQualityReport:
    dataset_name: str
    raw_rows: int
    retained_rows: int
    rejected_missing: int
    rejected_duplicates: int
    rejected_physical_bounds: int
    rejected_geo_or_time: int
    notes: List[str]

    def to_dict(self) -> Dict:
        return asdict(self)


def validate_bounds(series: pd.Series, low: float, high: float) -> pd.Series:
    return series.notna() & np.isfinite(series.astype(float)) & (series >= low) & (series <= high)


def validate_india_geo(df: pd.DataFrame, lat_col: str = "latitude", lon_col: str = "longitude") -> pd.Series:
    return (
        df[lat_col].notna()
        & df[lon_col].notna()
        & (df[lat_col] >= 6.0)
        & (df[lat_col] <= 38.0)
        & (df[lon_col] >= 68.0)
        & (df[lon_col] <= 98.0)
    )


def clean_era5_daily(df: pd.DataFrame) -> Tuple[pd.DataFrame, DatasetQualityReport]:
    raw_n = len(df)
    notes: List[str] = []
    work = df.copy()
    work["time"] = pd.to_datetime(work["time"], errors="coerce")

    req_cols = [
        "time",
        "hub_id",
        "temperature_2m_mean",
        "temperature_2m_max",
        "temperature_2m_min",
        "relative_humidity_2m_mean",
        "precipitation_sum",
        "et0_fao_evapotranspiration",
        "soil_moisture_0_to_7cm_mean",
        "soil_moisture_7_to_28cm_mean",
        "vapour_pressure_deficit_max",
        "wind_speed_10m_max",
        "wind_gusts_10m_max",
        "shortwave_radiation_sum",
    ]
    missing_mask = work[req_cols].isna().any(axis=1)
    rej_miss = int(missing_mask.sum())
    work = work[~missing_mask].copy()

    before_dup = len(work)
    work = work.drop_duplicates(subset=["hub_id", "time"]).sort_values(["hub_id", "time"]).reset_index(drop=True)
    rej_dup = before_dup - len(work)

    b = PHYSICAL_BOUNDS
    bounds_ok = (
        validate_bounds(work["temperature_2m_mean"], *b["temp_c"])
        & validate_bounds(work["temperature_2m_max"], *b["temp_c"])
        & validate_bounds(work["temperature_2m_min"], *b["temp_c"])
        & (work["temperature_2m_max"] >= work["temperature_2m_min"] - 0.1)
        & validate_bounds(work["relative_humidity_2m_mean"], *b["humidity_pct"])
        & validate_bounds(work["precipitation_sum"], *b["precip_mm_day"])
        & validate_bounds(work["et0_fao_evapotranspiration"], *b["et0_mm_day"])
        & validate_bounds(work["soil_moisture_0_to_7cm_mean"], *b["soil_moisture_m3"])
        & validate_bounds(work["soil_moisture_7_to_28cm_mean"], *b["soil_moisture_m3"])
        & validate_bounds(work["wind_speed_10m_max"], *b["wind_kmh"])
    )
    rej_bounds = int((~bounds_ok).sum())
    work = work[bounds_ok].copy()

    geo_time_ok = validate_india_geo(work) & (work["time"] <= pd.Timestamp("2026-12-07"))
    rej_geo = int((~geo_time_ok).sum())
    work = work[geo_time_ok].copy()

    notes.append(f"Hubs retained: {work['hub_id'].nunique()}")
    return work.reset_index(drop=True), DatasetQualityReport(
        dataset_name="open_meteo_era5_daily",
        raw_rows=raw_n,
        retained_rows=len(work),
        rejected_missing=rej_miss,
        rejected_duplicates=rej_dup,
        rejected_physical_bounds=rej_bounds,
        rejected_geo_or_time=rej_geo,
        notes=notes,
    )


def clean_era5_hourly(df: pd.DataFrame) -> Tuple[pd.DataFrame, DatasetQualityReport]:
    raw_n = len(df)
    work = df.copy()
    work["time"] = pd.to_datetime(work["time"], errors="coerce")
    req = ["time", "hub_id", "temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m", "wind_gusts_10m"]
    missing_mask = work[req].isna().any(axis=1)
    rej_miss = int(missing_mask.sum())
    work = work[~missing_mask].copy()

    before_dup = len(work)
    work = work.drop_duplicates(subset=["hub_id", "time"]).sort_values(["hub_id", "time"]).reset_index(drop=True)
    rej_dup = before_dup - len(work)

    b = PHYSICAL_BOUNDS
    bounds_ok = (
        validate_bounds(work["temperature_2m"], *b["temp_c"])
        & validate_bounds(work["relative_humidity_2m"], *b["humidity_pct"])
        & validate_bounds(work["precipitation"], 0.0, 200.0)
        & validate_bounds(work["wind_speed_10m"], *b["wind_kmh"])
        & validate_bounds(work["wind_gusts_10m"], *b["wind_kmh"])
    )
    rej_bounds = int((~bounds_ok).sum())
    work = work[bounds_ok].copy()

    geo_ok = validate_india_geo(work)
    rej_geo = int((~geo_ok).sum())
    work = work[geo_ok].copy()
    return work.reset_index(drop=True), DatasetQualityReport(
        dataset_name="open_meteo_era5_hourly_spray",
        raw_rows=raw_n,
        retained_rows=len(work),
        rejected_missing=rej_miss,
        rejected_duplicates=rej_dup,
        rejected_physical_bounds=rej_bounds,
        rejected_geo_or_time=rej_geo,
        notes=[f"Hourly hubs: {work['hub_id'].nunique()}"],
    )


def assert_chronological_no_leakage(
    train_dates: pd.Series,
    val_dates: Optional[pd.Series],
    test_dates: pd.Series,
    context: str,
) -> None:
    tr_max = pd.to_datetime(train_dates).max()
    te_min = pd.to_datetime(test_dates).min()
    if tr_max >= te_min:
        raise AssertionError(f"Temporal leakage in {context}: train_max={tr_max} >= test_min={te_min}")
    if val_dates is not None and len(val_dates) > 0:
        va_min = pd.to_datetime(val_dates).min()
        va_max = pd.to_datetime(val_dates).max()
        if tr_max >= va_min or va_max >= te_min:
            raise AssertionError(
                f"Temporal leakage in {context}: train_max={tr_max}, val=[{va_min}, {va_max}], test_min={te_min}"
            )


def assert_group_no_leakage(train_groups: pd.Series, test_groups: pd.Series, context: str) -> None:
    overlap = set(train_groups.dropna().unique()) & set(test_groups.dropna().unique())
    if overlap:
        raise AssertionError(f"Group contamination in {context}: {len(overlap)} shared groups")
