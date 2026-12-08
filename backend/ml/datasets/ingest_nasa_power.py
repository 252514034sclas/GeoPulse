"""
Reusable NASA POWER agroclimatology ingestion pipeline aligned with ICRISAT district centroids.
Downloads genuine 1990-2017 daily meteorology and root-zone wetness across Indian agricultural districts.
"""
from __future__ import annotations

import difflib
import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd
import requests

from ml.config import RAW_DATA_DIR
from ml.datasets.district_geo import load_icrisat_district_centroids

NASA_POWER_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
NASA_PARAMS = "T2M,T2M_MAX,T2M_MIN,RH2M,PRECTOTCORR,ALLSKY_SFC_SW_DWN,GWETROOT,GWETTOP"


def _norm_name(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(s).lower()).strip()


def match_icrisat_districts_to_centroids() -> pd.DataFrame:
    icrisat_path = RAW_DATA_DIR / "icrisat_allcrops.csv"
    icr = pd.read_csv(icrisat_path)
    geo = load_icrisat_district_centroids()

    # Split "Dist Name, State Name"
    parsed_geo = []
    for _, row in geo.iterrows():
        raw_ds = str(row.get("dist_state", ""))
        parts = [p.strip() for p in raw_ds.rsplit(",", 1)]
        d_part = parts[0] if parts else raw_ds
        s_part = parts[1] if len(parts) > 1 else ""
        if row["centroid_lat"] is not None and row["centroid_lon"] is not None:
            parsed_geo.append(
                {
                    "geo_dist_raw": d_part,
                    "geo_state_raw": s_part,
                    "geo_dist_norm": _norm_name(d_part),
                    "geo_state_norm": _norm_name(s_part),
                    "centroid_lat": float(row["centroid_lat"]),
                    "centroid_lon": float(row["centroid_lon"]),
                }
            )
    geo_df = pd.DataFrame(parsed_geo)

    dists = icr[["Dist Code", "State Name", "Dist Name"]].drop_duplicates().copy()
    matched_rows = []
    for _, r in dists.iterrows():
        st_norm = _norm_name(r["State Name"])
        dt_norm = _norm_name(r["Dist Name"])
        st_sub = geo_df[geo_df["geo_state_norm"] == st_norm]
        if st_sub.empty:
            st_sub = geo_df[geo_df["geo_state_norm"].str.contains(st_norm[:6], na=False)]
        if st_sub.empty:
            continue

        exact = st_sub[st_sub["geo_dist_norm"] == dt_norm]
        lat = lon = None
        method = None
        if not exact.empty:
            lat = float(exact.iloc[0]["centroid_lat"])
            lon = float(exact.iloc[0]["centroid_lon"])
            method = "exact"
        else:
            cand = st_sub["geo_dist_norm"].tolist()
            # Handle composite names like "South Arcot / Cuddalore" or "Chengalpattu MGR / Kanchipuram"
            tokens = [t.strip() for t in re.split(r"[/()]", str(r["Dist Name"])) if len(t.strip()) >= 4]
            best = difflib.get_close_matches(dt_norm, cand, n=1, cutoff=0.72)
            if not best:
                for tok in tokens:
                    tok_norm = _norm_name(tok)
                    sub_hit = st_sub[st_sub["geo_dist_norm"].str.contains(tok_norm, na=False)]
                    if not sub_hit.empty:
                        lat = float(sub_hit.iloc[0]["centroid_lat"])
                        lon = float(sub_hit.iloc[0]["centroid_lon"])
                        method = f"token:{tok_norm}"
                        break
                    best = difflib.get_close_matches(tok_norm, cand, n=1, cutoff=0.75)
                    if best:
                        break
            if lat is None and best:
                hit = st_sub[st_sub["geo_dist_norm"] == best[0]].iloc[0]
                lat = float(hit["centroid_lat"])
                lon = float(hit["centroid_lon"])
                method = f"fuzzy:{best[0]}"
        if lat is not None and lon is not None:
            matched_rows.append(
                {
                    "Dist Code": int(r["Dist Code"]),
                    "State Name": r["State Name"],
                    "Dist Name": r["Dist Name"],
                    "centroid_lat": lat,
                    "centroid_lon": lon,
                    "match_method": method,
                }
            )
    return pd.DataFrame(matched_rows)


def select_representative_districts(matched: pd.DataFrame, max_districts: int = 180) -> pd.DataFrame:
    icr = pd.read_csv(RAW_DATA_DIR / "icrisat_allcrops.csv")
    # Sum total cropped area across the 5 crops per district so top agricultural districts + ALL TN districts are included
    area_cols = [c for c in icr.columns if "Area (1000 ha)" in c]
    for ac in area_cols:
        icr[ac] = icr[ac].where(icr[ac] > 0.0, 0.0)
    icr["total_area"] = icr[area_cols].fillna(0.0).sum(axis=1)
    agg = icr.groupby(["Dist Code", "State Name", "Dist Name"], as_index=False)["total_area"].mean()
    merged = matched.merge(agg, on=["Dist Code", "State Name", "Dist Name"], how="inner")

    tn = merged[merged["State Name"] == "Tamil Nadu"].copy()
    others = merged[merged["State Name"] != "Tamil Nadu"].copy()
    # Pick top 10 districts per non-TN state by mean cropped area to broaden cross-state climate diversity cleanly
    per_state = (
        others.sort_values("total_area", ascending=False)
        .groupby("State Name", as_index=False)
        .head(10)
    )
    selected = pd.concat([tn, per_state], ignore_index=True).drop_duplicates(subset=["Dist Code"])
    if len(selected) > max_districts:
        # Preserve all TN rows + top others
        rest = selected[selected["State Name"] != "Tamil Nadu"].sort_values("total_area", ascending=False).head(max_districts - len(tn))
        selected = pd.concat([tn, rest], ignore_index=True)
    return selected.reset_index(drop=True)


def _fetch_one_district(row: Dict, out_dir: Path) -> Optional[Path]:
    dc = int(row["Dist Code"])
    p = out_dir / f"nasa_power_dist_{dc}.json"
    if p.exists():
        return p
    params = {
        "parameters": NASA_PARAMS,
        "community": "AG",
        "longitude": row["centroid_lon"],
        "latitude": row["centroid_lat"],
        "start": "19900101",
        "end": "20171231",
        "format": "JSON",
    }
    resp = requests.get(NASA_POWER_URL, params=params, timeout=60)
    resp.raise_for_status()
    payload = resp.json()
    p.write_text(json.dumps(payload), encoding="utf-8")
    return p


def _summarize_annual_seasons(payload: Dict, meta: Dict) -> List[Dict]:
    params_data = payload.get("properties", {}).get("parameter", {})
    if not params_data or "T2M" not in params_data:
        return []
    dates = sorted(params_data["T2M"].keys())
    rows = []
    for d in dates:
        rows.append(
            {
                "date": d,
                "year": int(d[:4]),
                "month": int(d[4:6]),
                "t2m": params_data.get("T2M", {}).get(d, -999.0),
                "t2m_max": params_data.get("T2M_MAX", {}).get(d, -999.0),
                "t2m_min": params_data.get("T2M_MIN", {}).get(d, -999.0),
                "rh2m": params_data.get("RH2M", {}).get(d, -999.0),
                "rain": params_data.get("PRECTOTCORR", {}).get(d, -999.0),
                "solar": params_data.get("ALLSKY_SFC_SW_DWN", {}).get(d, -999.0),
                "gwetroot": params_data.get("GWETROOT", {}).get(d, -999.0),
                "gwettop": params_data.get("GWETTOP", {}).get(d, -999.0),
            }
        )
    df = pd.DataFrame(rows)
    for col in ["t2m", "t2m_max", "t2m_min", "rh2m", "rain", "solar", "gwetroot", "gwettop"]:
        df[col] = df[col].where(df[col] > -900.0)

    out_records = []
    for yr, grp in df.groupby("year"):
        if grp["t2m"].notna().sum() < 300:
            continue
        kharif = grp[grp["month"].isin([6, 7, 8, 9, 10])]
        rabi = grp[grp["month"].isin([11, 12, 1, 2, 3])]
        out_records.append(
            {
                "Dist Code": int(meta["Dist Code"]),
                "Year": int(yr),
                "State Name": meta["State Name"],
                "Dist Name": meta["Dist Name"],
                "centroid_lat": float(meta["centroid_lat"]),
                "centroid_lon": float(meta["centroid_lon"]),
                "ann_t2m_mean": round(float(grp["t2m"].mean()), 3),
                "ann_t2m_max_mean": round(float(grp["t2m_max"].mean()), 3),
                "ann_t2m_min_mean": round(float(grp["t2m_min"].mean()), 3),
                "ann_rain_mm": round(float(grp["rain"].sum()), 2),
                "ann_rh2m_mean": round(float(grp["rh2m"].mean()), 2),
                "ann_solar_mean": round(float(grp["solar"].mean()), 3),
                "ann_gwetroot_mean": round(float(grp["gwetroot"].mean()), 4),
                "ann_gwettop_mean": round(float(grp["gwettop"].mean()), 4),
                "heat_days_gt35": int((grp["t2m_max"] > 35.0).sum()),
                "heat_days_gt38": int((grp["t2m_max"] > 38.0).sum()),
                "wet_days_gt2mm": int((grp["rain"] >= 2.0).sum()),
                "heavy_rain_days_gt25mm": int((grp["rain"] >= 25.0).sum()),
                "kharif_rain_mm": round(float(kharif["rain"].sum()), 2),
                "kharif_t2m_mean": round(float(kharif["t2m"].mean()), 3),
                "kharif_gwetroot_mean": round(float(kharif["gwetroot"].mean()), 4),
                "rabi_rain_mm": round(float(rabi["rain"].sum()), 2),
                "rabi_t2m_mean": round(float(rabi["t2m"].mean()), 3),
                "rabi_gwetroot_mean": round(float(rabi["gwetroot"].mean()), 4),
            }
        )
    return out_records


def ingest_nasa_power_for_icrisat(max_districts: int = 180) -> Path:
    out_dir = RAW_DATA_DIR / "nasa_power"
    out_dir.mkdir(parents=True, exist_ok=True)
    matched = match_icrisat_districts_to_centroids()
    selected = select_representative_districts(matched, max_districts=max_districts)
    selected.to_csv(out_dir / "selected_icrisat_districts.csv", index=False)

    records = selected.to_dict("records")
    annual_summaries: List[Dict] = []

    with ThreadPoolExecutor(max_workers=6) as pool:
        future_map = {pool.submit(_fetch_one_district, r, out_dir): r for r in records}
        for fut in as_completed(future_map):
            meta = future_map[fut]
            try:
                p = fut.result()
                if p and p.exists():
                    payload = json.loads(p.read_text(encoding="utf-8"))
                    annual_summaries.extend(_summarize_annual_seasons(payload, meta))
            except Exception as exc:
                print(f"NASA POWER skip dist {meta['Dist Code']} ({meta['Dist Name']}): {exc}")

    df_out = pd.DataFrame(annual_summaries)
    csv_out = out_dir / "nasa_power_district_annual_1990_2017.csv"
    df_out.to_csv(csv_out, index=False)
    return csv_out


if __name__ == "__main__":
    out_p = ingest_nasa_power_for_icrisat(max_districts=180)
    df = pd.read_csv(out_p)
    print(f"NASA POWER ANNUAL SAVED: {out_p} shape={df.shape} dists={df['Dist Code'].nunique()}")
