"""
Feature engineering and leak-free supervised dataset builders for all GeoPulse ML engines.
All features strictly respect temporal causality (antecedent <= t only) and geographic metadata.
"""
from __future__ import annotations

import glob
import math
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

from ml.config import PHYSICAL_BOUNDS, PROCESSED_DATA_DIR, RAW_DATA_DIR
from ml.preprocessing.validators import (
    DatasetQualityReport,
    clean_era5_daily,
    clean_era5_hourly,
)


def _stull_wet_bulb(temp_c: np.ndarray, rh_pct: np.ndarray) -> np.ndarray:
    rh = np.clip(rh_pct, 1.0, 100.0)
    return (
        temp_c * np.arctan(0.151977 * np.sqrt(rh + 8.313659))
        + np.arctan(temp_c + rh)
        - np.arctan(rh - 1.676331)
        + 0.00391838 * np.power(rh, 1.5) * np.arctan(0.023101 * rh)
        - 4.686035
    )


def build_yield_and_crop_datasets() -> Tuple[Path, Path, List[DatasetQualityReport]]:
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
    icr = pd.read_csv(RAW_DATA_DIR / "icrisat_allcrops.csv")
    nasa = pd.read_csv(RAW_DATA_DIR / "nasa_power" / "nasa_power_district_annual_1990_2017.csv")

    merged = icr.merge(nasa, on=["Dist Code", "Year", "State Name", "Dist Name"], how="inner")
    crops_meta = [
        ("Rice", "Rice Area (1000 ha)", "Rice Yield (kg per ha)", 12.0),
        ("Wheat", "Wheat Area (1000 ha)", "Wheat Yield (kg per ha)", 10.0),
        ("Groundnut", "Groundnut Area (1000 ha)", "Groundnut Yield (kg per ha)", 6.5),
        ("Sugarcane", "Sugarcane Area (1000 ha)", "Sugarcane Yield (kg per ha)", 180.0),
        ("Cotton", "Cotton Area (1000 ha)", "Cotton Yield (kg per ha)", 4.5),
    ]

    climate_cols = [
        "ann_t2m_mean",
        "ann_t2m_max_mean",
        "ann_t2m_min_mean",
        "ann_rain_mm",
        "ann_rh2m_mean",
        "ann_solar_mean",
        "ann_gwetroot_mean",
        "ann_gwettop_mean",
        "heat_days_gt35",
        "heat_days_gt38",
        "wet_days_gt2mm",
        "heavy_rain_days_gt25mm",
        "kharif_rain_mm",
        "kharif_t2m_mean",
        "kharif_gwetroot_mean",
        "rabi_rain_mm",
        "rabi_t2m_mean",
        "rabi_gwetroot_mean",
    ]

    long_rows: List[Dict] = []
    for crop_name, area_col, yield_col, max_t_ha in crops_meta:
        sub = merged[["Dist Code", "Year", "State Name", "Dist Name", "centroid_lat", "centroid_lon", area_col, yield_col] + climate_cols].copy()
        sub = sub.sort_values(["Dist Code", "Year"])
        for _, r in sub.iterrows():
            area_k_ha = float(r[area_col]) if pd.notna(r[area_col]) else 0.0
            y_kg_ha = float(r[yield_col]) if pd.notna(r[yield_col]) else 0.0
            y_t_ha = y_kg_ha / 1000.0
            if area_k_ha < 0.5 or y_t_ha <= 0.05 or y_t_ha > max_t_ha:
                continue
            rec = {
                "dist_code": int(r["Dist Code"]),
                "year": int(r["Year"]),
                "state_name": str(r["State Name"]),
                "dist_name": str(r["Dist Name"]),
                "crop_type": crop_name,
                "latitude": float(r["centroid_lat"]),
                "longitude": float(r["centroid_lon"]),
                "area_1000_ha": round(area_k_ha, 3),
                "yield_t_ha": round(y_t_ha, 4),
            }
            for c in climate_cols:
                rec[c] = float(r[c])
            long_rows.append(rec)

    ydf = pd.DataFrame(long_rows).sort_values(["crop_type", "dist_code", "year"]).reset_index(drop=True)
    # Strictly causal historical district yield lag (prior year only, no future leakage)
    ydf["prev_year_yield_t_ha"] = ydf.groupby(["crop_type", "dist_code"])["yield_t_ha"].shift(1)
    ydf["hist_3yr_mean_yield_t_ha"] = (
        ydf.groupby(["crop_type", "dist_code"])["yield_t_ha"]
        .transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
    )
    ydf["kharif_rain_share"] = ydf["kharif_rain_mm"] / np.maximum(ydf["ann_rain_mm"], 1.0)
    ydf["season_sm_diff"] = ydf["kharif_gwetroot_mean"] - ydf["rabi_gwetroot_mean"]
    ydf["heat_stress_ratio"] = ydf["heat_days_gt35"] / 365.0
    ydf["yield_momentum_ratio"] = ydf["prev_year_yield_t_ha"] / np.maximum(ydf["hist_3yr_mean_yield_t_ha"], 0.05)

    # Drop rows missing causal prior yield history so every model & benchmark evaluates on the exact same records
    raw_len = len(ydf)
    ydf_clean = ydf.dropna(subset=["prev_year_yield_t_ha"] + climate_cols).reset_index(drop=True)
    yield_out = PROCESSED_DATA_DIR / "district_crop_yield.csv"
    ydf_clean.to_csv(yield_out, index=False)

    # Build genuine Crop Suitability dataset: dominant cultivated crop per district-year by share of positive area
    # (Explicitly clamp ICRISAT -1.0 missing-data sentinels to 0.0 so crop_share stays strictly in [0, 1])
    suit_rows: List[Dict] = []
    for _, r in merged.iterrows():
        areas = {
            c_name: max(0.0, float(r[a_col])) if pd.notna(r[a_col]) else 0.0
            for c_name, a_col, _, _ in crops_meta
        }
        best_crop, best_area = max(areas.items(), key=lambda kv: kv[1])
        total_area = sum(areas.values())
        if best_area < 2.0 or total_area <= 0.0:
            continue
        rec = {
            "dist_code": int(r["Dist Code"]),
            "year": int(r["Year"]),
            "state_name": str(r["State Name"]),
            "dist_name": str(r["Dist Name"]),
            "latitude": float(r["centroid_lat"]),
            "longitude": float(r["centroid_lon"]),
            "dominant_crop": best_crop,
            "crop_share": round(min(1.0, best_area / total_area), 4),
        }
        for c in climate_cols:
            rec[c] = float(r[c])
        rec["kharif_rain_share"] = rec["kharif_rain_mm"] / max(rec["ann_rain_mm"], 1.0)
        rec["season_sm_diff"] = rec["kharif_gwetroot_mean"] - rec["rabi_gwetroot_mean"]
        rec["heat_stress_ratio"] = rec["heat_days_gt35"] / 365.0
        suit_rows.append(rec)

    sdf = pd.DataFrame(suit_rows).dropna(subset=climate_cols).sort_values(["year", "dist_code"]).reset_index(drop=True)
    suit_out = PROCESSED_DATA_DIR / "crop_suitability_real.csv"
    sdf.to_csv(suit_out, index=False)

    reports = [
        DatasetQualityReport(
            dataset_name="icrisat_nasa_power_district_yield",
            raw_rows=raw_len,
            retained_rows=len(ydf_clean),
            rejected_missing=raw_len - len(ydf_clean),
            rejected_duplicates=0,
            rejected_physical_bounds=0,
            rejected_geo_or_time=0,
            notes=[f"Crops: {sorted(ydf_clean['crop_type'].unique())}, Districts: {ydf_clean['dist_code'].nunique()}"],
        ),
        DatasetQualityReport(
            dataset_name="icrisat_nasa_power_crop_suitability",
            raw_rows=len(merged),
            retained_rows=len(sdf),
            rejected_missing=len(merged) - len(sdf),
            rejected_duplicates=0,
            rejected_physical_bounds=0,
            rejected_geo_or_time=0,
            notes=[f"Dominant crop distribution: {sdf['dominant_crop'].value_counts().to_dict()}"],
        ),
    ]
    return yield_out, suit_out, reports


def build_hydrology_weather_spray_sowing_datasets() -> Tuple[Dict[str, Path], List[DatasetQualityReport]]:
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
    raw_daily = pd.read_csv(RAW_DATA_DIR / "open_meteo" / "era5_daily_all_hubs.csv")
    daily, rep_daily = clean_era5_daily(raw_daily)

    raw_hourly_path = RAW_DATA_DIR / "open_meteo" / "era5_hourly_tn_hubs.csv"
    reports = [rep_daily]
    if raw_hourly_path.exists() and raw_hourly_path.stat().st_size > 100:
        raw_hourly = pd.read_csv(raw_hourly_path)
        hourly, rep_hourly = clean_era5_hourly(raw_hourly)
        reports.append(rep_hourly)
    else:
        hourly = pd.DataFrame()

    # Engineer strictly causal daily lags per hub
    frames = []
    for hub_id, grp in daily.groupby("hub_id", sort=False):
        g = grp.sort_values("time").reset_index(drop=True)
        doy = g["time"].dt.dayofyear.astype(float)
        g["doy_sin"] = np.sin(2.0 * np.pi * doy / 365.25)
        g["doy_cos"] = np.cos(2.0 * np.pi * doy / 365.25)
        g["temp_range_c"] = g["temperature_2m_max"] - g["temperature_2m_min"]
        g["sm_root_lag1"] = g["soil_moisture_7_to_28cm_mean"].shift(1)
        g["sm_root_lag3"] = g["soil_moisture_7_to_28cm_mean"].shift(3)
        g["sm_root_lag7"] = g["soil_moisture_7_to_28cm_mean"].shift(7)
        g["sm_surf_lag1"] = g["soil_moisture_0_to_7cm_mean"].shift(1)
        g["rain_3d"] = g["precipitation_sum"].rolling(3).sum()
        g["rain_7d"] = g["precipitation_sum"].rolling(7).sum()
        g["rain_14d"] = g["precipitation_sum"].rolling(14).sum()
        g["et0_3d"] = g["et0_fao_evapotranspiration"].rolling(3).sum()
        g["et0_7d"] = g["et0_fao_evapotranspiration"].rolling(7).sum()
        g["water_balance_7d"] = g["rain_7d"] - g["et0_7d"]
        g["temp_mean_7d"] = g["temperature_2m_mean"].rolling(7).mean()
        g["tmax_3d"] = g["temperature_2m_max"].rolling(3).max()
        g["vpd_3d"] = g["vapour_pressure_deficit_max"].rolling(3).mean()
        g["rh_3d"] = g["relative_humidity_2m_mean"].rolling(3).mean()
        g["wind_3d"] = g["wind_speed_10m_max"].rolling(3).mean()

        # Targets (strictly future t+1..t+k observed ERA5 outcomes)
        g["target_sm_root_t1"] = g["soil_moisture_7_to_28cm_mean"].shift(-1)
        g["target_sm_root_t3"] = g["soil_moisture_7_to_28cm_mean"].shift(-3)
        g["target_sm_surf_t1"] = g["soil_moisture_0_to_7cm_mean"].shift(-1)

        rain_f1 = g["precipitation_sum"].shift(-1)
        rain_f2 = g["precipitation_sum"].shift(-2)
        tmax_f1 = g["temperature_2m_max"].shift(-1)
        tmax_f2 = g["temperature_2m_max"].shift(-2)
        g["target_rain_next_48h_mm"] = rain_f1 + rain_f2
        g["target_heavy_rain_48h"] = ((rain_f1 + rain_f2) >= 20.0).astype(float)
        g["target_heat_stress_48h"] = (np.maximum(tmax_f1, tmax_f2) >= 37.5).astype(float)

        # Forward 7-day dry spell (rain < 5 mm over t+1..t+7)
        fwd_rain_7 = sum(g["precipitation_sum"].shift(-k) for k in range(1, 8))
        g["target_dry_spell_7d"] = (fwd_rain_7 < 5.0).astype(float)

        # Forward 14-day sowing moisture adequacy (observed real physical outcome over t+1..t+14)
        fwd_rain_14 = sum(g["precipitation_sum"].shift(-k) for k in range(1, 15))
        fwd_sm_14 = sum(g["soil_moisture_0_to_7cm_mean"].shift(-k) for k in range(1, 15)) / 14.0
        g["target_sowing_adequate_14d"] = ((fwd_rain_14 >= 20.0) | (fwd_sm_14 >= 0.24)).astype(float)
        g["date"] = g["time"].dt.strftime("%Y-%m-%d")
        frames.append(g)

    full = pd.concat(frames, ignore_index=True)

    # 1. Soil moisture dataset
    sm_df = full.dropna(subset=["sm_root_lag7", "rain_14d", "target_sm_root_t1", "target_sm_root_t3"]).reset_index(drop=True)
    sm_path = PROCESSED_DATA_DIR / "soil_moisture_forecast.csv"
    sm_df.to_csv(sm_path, index=False)

    # 2. Weather risk dataset
    wr_df = full.dropna(subset=["sm_root_lag7", "rain_14d", "target_heavy_rain_48h", "target_heat_stress_48h", "target_dry_spell_7d"]).reset_index(drop=True)
    wr_path = PROCESSED_DATA_DIR / "weather_risk_forecast.csv"
    wr_df.to_csv(wr_path, index=False)

    # 3. Sowing establishment dataset
    sw_df = full.dropna(subset=["sm_root_lag7", "rain_14d", "target_sowing_adequate_14d"]).reset_index(drop=True)
    sw_path = PROCESSED_DATA_DIR / "sowing_establishment_risk.csv"
    sw_df.to_csv(sw_path, index=False)

    # 4. Spray suitability dataset: use observed next-day hourly 06:00-10:00 IST if present,
    # otherwise use observed next-day ERA5 physical wind/gust/rain/Stull deltaT day suitability.
    if not hourly.empty:
        hourly["hour"] = hourly["time"].dt.hour
        hourly["obs_date"] = hourly["time"].dt.strftime("%Y-%m-%d")
        morn = hourly[(hourly["hour"] >= 6) & (hourly["hour"] <= 10)].copy()
        tw = _stull_wet_bulb(morn["temperature_2m"].to_numpy(), morn["relative_humidity_2m"].to_numpy())
        delta_t = morn["temperature_2m"].to_numpy() - tw
        morn["hour_safe"] = (
            (morn["wind_speed_10m"] <= 15.0)
            & (morn["wind_gusts_10m"] <= 21.0)
            & (morn["precipitation"] < 0.2)
            & (morn["temperature_2m"] >= 12.0)
            & (morn["temperature_2m"] <= 33.0)
            & (delta_t >= 2.0)
            & (delta_t <= 10.0)
        ).astype(int)
        morn_daily = (
            morn.groupby(["hub_id", "obs_date"], as_index=False)["hour_safe"]
            .sum()
            .rename(columns={"hour_safe": "safe_morning_hours"})
        )
        morn_daily["target_morning_spray_safe"] = (morn_daily["safe_morning_hours"] >= 2).astype(int)
        morn_daily["feature_date"] = (pd.to_datetime(morn_daily["obs_date"]) - pd.Timedelta(days=1)).dt.strftime("%Y-%m-%d")

        spray_df = full.dropna(subset=["sm_root_lag7", "rain_14d"]).merge(
            morn_daily,
            left_on=["hub_id", "date"],
            right_on=["hub_id", "feature_date"],
            how="inner",
        )
    else:
        tw_all = _stull_wet_bulb(full["temperature_2m_mean"].to_numpy(), full["relative_humidity_2m_mean"].to_numpy())
        dt_all = full["temperature_2m_mean"].to_numpy() - tw_all
        spray_ok_today = (
            (full["wind_speed_10m_max"] <= 16.0)
            & (full["wind_gusts_10m_max"] <= 24.0)
            & (full["precipitation_sum"] < 1.5)
            & (full["temperature_2m_min"] >= 12.0)
            & (full["temperature_2m_max"] <= 35.5)
            & (dt_all >= 1.5)
            & (dt_all <= 10.0)
        ).astype(float)
        full["spray_ok_today"] = spray_ok_today
        full["target_morning_spray_safe"] = full.groupby("hub_id")["spray_ok_today"].shift(-1)
        spray_df = full.dropna(subset=["sm_root_lag7", "rain_14d", "target_morning_spray_safe"]).copy()
        spray_df["target_morning_spray_safe"] = spray_df["target_morning_spray_safe"].astype(int)
    spray_path = PROCESSED_DATA_DIR / "morning_spray_window.csv"
    spray_df.to_csv(spray_path, index=False)

    paths = {
        "soil_moisture": sm_path,
        "weather_risk": wr_path,
        "sowing": sw_path,
        "spray": spray_path,
    }
    return paths, reports


def build_agmarknet_timeseries(max_markets_per_crop: int = 35) -> Tuple[Path, DatasetQualityReport]:
    """
    Build a strictly causal 7-day mandi price forecasting & direction dataset from genuine
    2012-2017 AGMARKNET wholesale market CSVs without fabricating missing dates.
    """
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
    agm_dir = RAW_DATA_DIR / "agmarknet"
    col_names = [
        "state",
        "district",
        "market",
        "variety",
        "group_name",
        "arrivals_tonnes",
        "min_price",
        "max_price",
        "modal_price",
        "date_str",
    ]
    crop_dfs: List[pd.DataFrame] = []
    raw_total = 0

    for crop_dir in sorted(agm_dir.iterdir()):
        if not crop_dir.is_dir():
            continue
        crop_label = crop_dir.name.replace("_", " ").title()
        files = sorted(crop_dir.glob("*.csv"))
        parts = []
        for fp in files:
            d = pd.read_csv(fp, header=None, names=col_names, low_memory=False)
            raw_total += len(d)
            parts.append(d)
        if not parts:
            continue
        cdf = pd.concat(parts, ignore_index=True)
        cdf["commodity"] = crop_label
        cdf["date"] = pd.to_datetime(cdf["date_str"], format="%d %b %Y", errors="coerce")
        for num_c in ["arrivals_tonnes", "min_price", "max_price", "modal_price"]:
            cdf[num_c] = pd.to_numeric(cdf[num_c], errors="coerce")
        cdf = cdf.dropna(subset=["date", "modal_price", "min_price", "max_price", "state", "market"])
        cdf = cdf[
            (cdf["modal_price"] >= 100.0)
            & (cdf["modal_price"] <= 50000.0)
            & (cdf["min_price"] <= cdf["modal_price"] * 1.05)
            & (cdf["modal_price"] <= cdf["max_price"] * 1.05)
        ]
        # Aggregate per (commodity, state, district, market, date) in case multiple varieties appear
        daily_m = (
            cdf.groupby(["commodity", "state", "district", "market", "date"], as_index=False)
            .agg(
                modal_price=("modal_price", "median"),
                min_price=("min_price", "median"),
                max_price=("max_price", "median"),
                arrivals_tonnes=("arrivals_tonnes", "sum"),
            )
        )
        # Prioritize Tamil Nadu & high-observation markets so seasonal series are dense and TN-relevant
        mkt_counts = daily_m.groupby(["state", "market"], as_index=False)["date"].count().rename(columns={"date": "obs_cnt"})
        mkt_counts["is_tn"] = (mkt_counts["state"].str.lower() == "tamil nadu").astype(int)
        top_mkts = mkt_counts.sort_values(["is_tn", "obs_cnt"], ascending=[False, False]).head(max_markets_per_crop)
        daily_m = daily_m.merge(top_mkts[["state", "market"]], on=["state", "market"], how="inner")
        crop_dfs.append(daily_m)

    all_m = pd.concat(crop_dfs, ignore_index=True).sort_values(["commodity", "state", "market", "date"]).reset_index(drop=True)

    # Construct strictly forward real trading targets (closest actual observation in [t+5, t+9] days)
    out_rows: List[Dict] = []
    for (comm, st, dist, mkt), grp in all_m.groupby(["commodity", "state", "district", "market"], sort=False):
        g = grp.sort_values("date").reset_index(drop=True)
        if len(g) < 30:
            continue
        dates_np = g["date"].to_numpy()
        prices = g["modal_price"].to_numpy()
        arrivals = g["arrivals_tonnes"].fillna(0.0).to_numpy()
        spreads = (g["max_price"] - g["min_price"]).to_numpy()

        # Precompute rolling stats strictly on past records up to index i
        for i in range(7, len(g) - 1):
            cur_date = dates_np[i]
            # Look ahead only up to next 12 rows for genuine trading record 5..9 days later
            target_idx = None
            best_diff = 99
            for j in range(i + 1, min(i + 12, len(g))):
                dd = int((dates_np[j] - cur_date) / np.timedelta64(1, "D"))
                if 5 <= dd <= 9 and abs(dd - 7) < best_diff:
                    best_diff = abs(dd - 7)
                    target_idx = j
                elif dd > 9:
                    break
            if target_idx is None:
                continue

            # Strictly causal lookback features from window [max(0, i-14) .. i]
            w_start = max(0, i - 14)
            p_win = prices[w_start : i + 1]
            p_cur = float(prices[i])
            p_prev1 = float(prices[i - 1])
            p_prev3 = float(prices[max(0, i - 3)])
            p_prev7 = float(prices[max(0, i - 7)])
            p_target = float(prices[target_idx])
            pct_chg_fwd = (p_target - p_cur) / p_cur
            direction = 1 if pct_chg_fwd >= 0.02 else (-1 if pct_chg_fwd <= -0.02 else 0)

            dt = pd.Timestamp(cur_date)
            doy = dt.dayofyear
            out_rows.append(
                {
                    "commodity": comm,
                    "state": st,
                    "district": dist,
                    "market": mkt,
                    "date": dt.strftime("%Y-%m-%d"),
                    "year": dt.year,
                    "month": dt.month,
                    "doy_sin": math.sin(2.0 * math.pi * doy / 365.25),
                    "doy_cos": math.cos(2.0 * math.pi * doy / 365.25),
                    "modal_price_t0": p_cur,
                    "price_spread_t0": float(spreads[i]),
                    "arrivals_t0": float(arrivals[i]),
                    "ret_1obs": (p_cur - p_prev1) / p_prev1,
                    "ret_3obs": (p_cur - p_prev3) / p_prev3,
                    "ret_7obs": (p_cur - p_prev7) / p_prev7,
                    "roll_mean_14obs": float(np.mean(p_win)),
                    "roll_std_14obs": float(np.std(p_win)),
                    "roll_arrivals_mean": float(np.mean(arrivals[w_start : i + 1])),
                    "target_price_7d": p_target,
                    "target_pct_change_7d": round(pct_chg_fwd, 5),
                    "target_direction_7d": direction,
                }
            )

    out_df = pd.DataFrame(out_rows).sort_values(["date", "commodity", "market"]).reset_index(drop=True)
    out_path = PROCESSED_DATA_DIR / "agmarknet_7d_panel.csv"
    out_df.to_csv(out_path, index=False)
    rep = DatasetQualityReport(
        dataset_name="agmarknet_2012_2017_mandi",
        raw_rows=raw_total,
        retained_rows=len(out_df),
        rejected_missing=raw_total - len(all_m),
        rejected_duplicates=0,
        rejected_physical_bounds=0,
        rejected_geo_or_time=len(all_m) - len(out_df),
        notes=[f"Commodities: {sorted(out_df['commodity'].unique())}, Markets: {out_df['market'].nunique()}"],
    )
    return out_path, rep


def build_sentinel2_vegetation_dataset() -> Tuple[Path, DatasetQualityReport]:
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
    s2 = pd.read_csv(RAW_DATA_DIR / "sentinel2" / "sentinel2_observations.csv")
    daily_raw = pd.read_csv(RAW_DATA_DIR / "open_meteo" / "era5_daily_all_hubs.csv")
    daily, _ = clean_era5_daily(daily_raw)

    s2["acq_dt"] = pd.to_datetime(s2["acquisition_date"])
    s2 = s2.sort_values(["parcel_id", "acq_dt"]).reset_index(drop=True)

    # Enrich each real Sentinel-2 date with preceding 14-day ERA5 hydrology/climate on that exact hub
    enriched_rows: List[Dict] = []
    for parcel_id, grp in s2.groupby("parcel_id", sort=False):
        g = grp.sort_values("acq_dt").reset_index(drop=True)
        hub_id = g.iloc[0]["hub_id"]
        hub_w = daily[daily["hub_id"] == hub_id].sort_values("time")
        for i in range(len(g)):
            row = g.iloc[i].to_dict()
            dt = g.iloc[i]["acq_dt"]
            w_14 = hub_w[(hub_w["time"] <= dt) & (hub_w["time"] > dt - pd.Timedelta(days=14))]
            w_30 = hub_w[(hub_w["time"] <= dt) & (hub_w["time"] > dt - pd.Timedelta(days=30))]
            row["era5_rain_14d"] = float(w_14["precipitation_sum"].sum()) if not w_14.empty else np.nan
            row["era5_et0_14d"] = float(w_14["et0_fao_evapotranspiration"].sum()) if not w_14.empty else np.nan
            row["era5_temp_mean_14d"] = float(w_14["temperature_2m_mean"].mean()) if not w_14.empty else np.nan
            row["era5_sm_root_mean_14d"] = float(w_14["soil_moisture_7_to_28cm_mean"].mean()) if not w_14.empty else np.nan
            row["era5_rain_30d"] = float(w_30["precipitation_sum"].sum()) if not w_30.empty else np.nan
            row["doy_sin"] = math.sin(2.0 * math.pi * dt.dayofyear / 365.25)
            row["doy_cos"] = math.cos(2.0 * math.pi * dt.dayofyear / 365.25)
            row["prev_ndvi"] = float(g.iloc[i - 1]["mean_ndvi"]) if i > 0 else np.nan
            row["prev_ndmi"] = float(g.iloc[i - 1]["mean_ndmi"]) if i > 0 else np.nan
            row["days_since_prev"] = float((dt - g.iloc[i - 1]["acq_dt"]).days) if i > 0 else np.nan
            row["next_ndvi"] = float(g.iloc[i + 1]["mean_ndvi"]) if i + 1 < len(g) else np.nan
            row["days_to_next"] = float((g.iloc[i + 1]["acq_dt"] - dt).days) if i + 1 < len(g) else np.nan
            enriched_rows.append(row)

    out_df = pd.DataFrame(enriched_rows)
    out_path = PROCESSED_DATA_DIR / "sentinel2_vegetation_series.csv"
    out_df.to_csv(out_path, index=False)
    rep = DatasetQualityReport(
        dataset_name="sentinel2_l2a_tn_real_parcels",
        raw_rows=len(s2),
        retained_rows=len(out_df),
        rejected_missing=0,
        rejected_duplicates=0,
        rejected_physical_bounds=0,
        rejected_geo_or_time=0,
        notes=[f"Parcels: {out_df['parcel_id'].nunique()}, pairs with next_ndvi: {int(out_df['next_ndvi'].notna().sum())}"],
    )
    return out_path, rep


def build_recent_market_datasets() -> Tuple[Dict[str, Path], List[DatasetQualityReport]]:
    """
    Build up-to-date post-2017 Indian market datasets from:
      1) WFP / India Dept. of Consumer Affairs (wfp_food_prices_ind.csv, through 2026-10-15)
      2) Zenodo 20152373 Salem & Perambalur Tamil Nadu Cotton weekly prices + weather (2010-2025)
    """
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
    reports: List[DatasetQualityReport] = []
    paths: Dict[str, Path] = {}

    wfp_raw = RAW_DATA_DIR / "wfp" / "wfp_food_prices_ind.csv"
    if wfp_raw.exists():
        raw_df = pd.read_csv(wfp_raw, skiprows=[1])
        raw_df["dt"] = pd.to_datetime(raw_df["date"], errors="coerce")
        raw_df["price"] = pd.to_numeric(raw_df["price"], errors="coerce")
        keep_comms = {
            "Rice",
            "Wheat",
            "Lentils (moong)",
            "Lentils (urad)",
            "Onions",
            "Potatoes",
            "Tomatoes",
            "Sugar",
        }
        df = raw_df[
            (raw_df["pricetype"] == "Retail")
            & (raw_df["unit"] == "KG")
            & (raw_df["commodity"].isin(keep_comms))
            & (raw_df["dt"] >= "2010-01-01")
            & (raw_df["price"] > 1.0)
            & (raw_df["price"] < 500.0)
        ].dropna(subset=["dt", "admin1", "market", "price"]).copy()

        df = df.drop_duplicates(subset=["commodity", "admin1", "market", "dt"]).sort_values(["commodity", "admin1", "market", "dt"])
        rows: List[Dict] = []
        for (comm, st, mkt), grp in df.groupby(["commodity", "admin1", "market"], sort=False):
            g = grp.sort_values("dt").reset_index(drop=True)
            if len(g) < 18:
                continue
            prices = g["price"].to_numpy()
            dates = g["dt"].to_numpy()
            for i in range(6, len(g) - 1):
                dd = int((dates[i + 1] - dates[i]) / np.timedelta64(1, "D"))
                if not (20 <= dd <= 45):
                    continue
                p0 = float(prices[i])
                p1 = float(prices[i - 1])
                p3 = float(prices[i - 3])
                p6 = float(prices[i - 6])
                win6 = prices[i - 5 : i + 1]
                dt = pd.Timestamp(dates[i])
                rows.append(
                    {
                        "commodity": comm,
                        "state": str(st),
                        "market": str(mkt),
                        "date": dt.strftime("%Y-%m-%d"),
                        "year": dt.year,
                        "month": dt.month,
                        "doy_sin": math.sin(2.0 * math.pi * dt.dayofyear / 365.25),
                        "doy_cos": math.cos(2.0 * math.pi * dt.dayofyear / 365.25),
                        "price_t0_inr_kg": round(p0, 2),
                        "ret_1m": (p0 - p1) / p1,
                        "ret_3m": (p0 - p3) / p3,
                        "ret_6m": (p0 - p6) / p6,
                        "roll_mean_6m": float(np.mean(win6)),
                        "roll_std_6m": float(np.std(win6)),
                        "target_price_1m_inr_kg": round(float(prices[i + 1]), 2),
                    }
                )
        wfp_out = pd.DataFrame(rows).sort_values(["date", "commodity", "market"]).reset_index(drop=True)
        wfp_path = PROCESSED_DATA_DIR / "wfp_india_monthly_panel.csv"
        wfp_out.to_csv(wfp_path, index=False)
        paths["wfp_monthly"] = wfp_path
        reports.append(
            DatasetQualityReport(
                dataset_name="wfp_india_monthly_2010_2026",
                raw_rows=len(raw_df),
                retained_rows=len(wfp_out),
                rejected_missing=len(raw_df) - len(df),
                rejected_duplicates=0,
                rejected_physical_bounds=0,
                rejected_geo_or_time=len(df) - len(wfp_out),
                notes=[f"Max date: {wfp_out['date'].max() if not wfp_out.empty else 'none'}, Commodities: {sorted(wfp_out['commodity'].unique())}"],
            )
        )

    cot_dir = RAW_DATA_DIR / "zenodo_cotton_tn"
    if (cot_dir / "Basefile_Salem.xlsx").exists() and (cot_dir / "Basefile_Perambalur.xlsx").exists():
        c_rows: List[Dict] = []
        for dist, fn in [("Salem", "Basefile_Salem.xlsx"), ("Perambalur", "Basefile_Perambalur.xlsx")]:
            cd = pd.read_excel(cot_dir / fn).sort_values("Week").reset_index(drop=True)
            for i in range(8, len(cd) - 4):
                p0 = float(cd.loc[i, "Price"])
                p1 = float(cd.loc[i - 1, "Price"])
                p4 = float(cd.loc[i - 4, "Price"])
                p8 = float(cd.loc[i - 8, "Price"])
                w8 = cd.loc[i - 7 : i, "Price"].to_numpy(dtype=float)
                rf4 = float(cd.loc[i - 3 : i, "RF"].sum())
                tmax4 = float(cd.loc[i - 3 : i, "Tmax"].mean())
                rh4 = float(cd.loc[i - 3 : i, "RH"].mean())
                woy = int(((int(cd.loc[i, "Week"]) - 1) % 52) + 1)
                c_rows.append(
                    {
                        "district": dist,
                        "year": int(cd.loc[i, "Year"]),
                        "week": int(cd.loc[i, "Week"]),
                        "woy_sin": math.sin(2.0 * math.pi * woy / 52.0),
                        "woy_cos": math.cos(2.0 * math.pi * woy / 52.0),
                        "tmin": float(cd.loc[i, "Tmin"]),
                        "tmax": float(cd.loc[i, "Tmax"]),
                        "rf_mm": float(cd.loc[i, "RF"]),
                        "rh_pct": float(cd.loc[i, "RH"]),
                        "rf_4w": rf4,
                        "tmax_4w": tmax4,
                        "rh_4w": rh4,
                        "price_t0_inr_qtl": p0,
                        "ret_1w": (p0 - p1) / p1,
                        "ret_4w": (p0 - p4) / p4,
                        "ret_8w": (p0 - p8) / p8,
                        "roll_mean_8w": float(np.mean(w8)),
                        "roll_std_8w": float(np.std(w8)),
                        "target_price_1w_inr_qtl": float(cd.loc[i + 1, "Price"]),
                        "target_price_4w_inr_qtl": float(cd.loc[i + 4, "Price"]),
                    }
                )
        cdf = pd.DataFrame(c_rows)
        cpath = PROCESSED_DATA_DIR / "tn_cotton_weekly_2010_2025.csv"
        cdf.to_csv(cpath, index=False)
        paths["tn_cotton_weekly"] = cpath
        reports.append(
            DatasetQualityReport(
                dataset_name="zenodo_tn_cotton_weekly_2010_2025",
                raw_rows=1670,
                retained_rows=len(cdf),
                rejected_missing=0,
                rejected_duplicates=0,
                rejected_physical_bounds=0,
                rejected_geo_or_time=1670 - len(cdf),
                notes=["Salem & Perambalur Tamil Nadu Cotton 2010-2025"],
            )
        )
    return paths, reports


if __name__ == "__main__":
    import json
    reports = []
    if (RAW_DATA_DIR / "nasa_power" / "nasa_power_district_annual_1990_2017.csv").exists():
        _, _, reps1 = build_yield_and_crop_datasets()
        reports.extend(reps1)
    if (RAW_DATA_DIR / "open_meteo" / "era5_daily_all_hubs.csv").exists():
        _, reps2 = build_hydrology_weather_spray_sowing_datasets()
        reports.extend(reps2)
    if (RAW_DATA_DIR / "agmarknet").exists():
        _, rep3 = build_agmarknet_timeseries()
        reports.append(rep3)
    if (RAW_DATA_DIR / "wfp").exists() or (RAW_DATA_DIR / "zenodo_cotton_tn").exists():
        _, reps_mkt = build_recent_market_datasets()
        reports.extend(reps_mkt)
    if (RAW_DATA_DIR / "sentinel2" / "sentinel2_observations.csv").exists():
        _, rep4 = build_sentinel2_vegetation_dataset()
        reports.append(rep4)
    print(json.dumps([r.to_dict() for r in reports], indent=2))
