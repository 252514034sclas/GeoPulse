"""
GeoPulse Historical Reanalysis & Market Archive Fallback Service.

Serves verified local historical meteorological and market reference records
when live external APIs (Open-Meteo Archive, AGMARKNET / data.gov.in) are
unreachable or unconfigured, while strictly preserving date stamps, unit
definitions (retail INR/kg vs wholesale INR/quintal), distance to hub, and
freshness disclaimers. Zero fabrication of live observations.
"""

from __future__ import annotations

import logging
import math
import os
from functools import lru_cache
from typing import Any, Dict, List, Optional

logger = logging.getLogger("geopulse.historical_archive")

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ERA5_CSV = os.path.join(_BACKEND_DIR, "ml", "datasets", "raw", "open_meteo", "era5_daily_all_hubs.csv")
_TN_COTTON_CSV = os.path.join(_BACKEND_DIR, "ml", "datasets", "processed", "tn_cotton_weekly_2010_2025.csv")
_WFP_CSV = os.path.join(_BACKEND_DIR, "ml", "datasets", "raw", "wfp", "wfp_food_prices_ind.csv")
_AGMARKNET_CSV = os.path.join(_BACKEND_DIR, "ml", "datasets", "processed", "agmarknet_7d_panel.csv")


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return round(2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a)), 1)


@lru_cache(maxsize=1)
def _load_era5_hubs() -> Dict[str, Any]:
    """Load ERA5-Land daily hub series once into memory."""
    if not os.path.exists(_ERA5_CSV):
        return {"hubs": [], "by_hub": {}}
    try:
        import pandas as pd

        df = pd.read_csv(_ERA5_CSV)
        hubs = (
            df[["hub_id", "hub_name", "state", "latitude", "longitude"]]
            .drop_duplicates()
            .to_dict(orient="records")
        )
        by_hub: Dict[str, List[Dict[str, Any]]] = {}
        for hub_id, grp in df.groupby("hub_id"):
            grp_sorted = grp.sort_values("time")
            by_hub[str(hub_id)] = grp_sorted.to_dict(orient="records")
        return {"hubs": hubs, "by_hub": by_hub}
    except Exception as exc:
        logger.warning("[HistoricalArchive] Failed loading ERA5 archive: %s", exc)
        return {"hubs": [], "by_hub": {}}


@lru_cache(maxsize=1)
def _load_market_archives() -> Dict[str, Any]:
    """Load summarized latest verified slices from TN Cotton, WFP India, and AGMARKNET archives."""
    import pandas as pd

    cotton_latest: List[Dict[str, Any]] = []
    wfp_latest: List[Dict[str, Any]] = []
    agmarknet_latest: List[Dict[str, Any]] = []

    if os.path.exists(_TN_COTTON_CSV):
        try:
            df = pd.read_csv(_TN_COTTON_CSV)
            for dist, grp in df.groupby("district"):
                latest = grp.sort_values(["year", "week"]).tail(4)
                last_row = latest.iloc[-1]
                cotton_latest.append(
                    {
                        "commodity": "Cotton",
                        "district": str(dist),
                        "state": "Tamil Nadu",
                        "modal_price": round(float(last_row["price_t0_inr_qtl"]), 1),
                        "min_price": round(float(latest["price_t0_inr_qtl"].min()), 1),
                        "max_price": round(float(latest["price_t0_inr_qtl"].max()), 1),
                        "trend_pct": round(float(last_row.get("ret_4w") or 0.0) * 100.0, 2),
                        "recorded_date": f"{int(last_row['year'])}-W{int(last_row['week'])}",
                        "unit": "INR / Quintal (Wholesale APMC)",
                        "pricetype": "Wholesale",
                        "source": "Zenodo TN Cotton APMC Archive (2010–2025)",
                    }
                )
        except Exception as exc:
            logger.warning("[HistoricalArchive] TN Cotton load error: %s", exc)

    if os.path.exists(_WFP_CSV):
        try:
            df = pd.read_csv(_WFP_CSV, usecols=["date", "admin1", "market", "commodity", "unit", "pricetype", "price"])
            df = df[df["date"] >= "2026-01-01"]
            if not df.empty:
                latest_date = str(df["date"].max())
                recent = df[df["date"] == latest_date]
                for (comm, st, unit, ptype), grp in recent.groupby(["commodity", "admin1", "unit", "pricetype"]):
                    wfp_latest.append(
                        {
                            "commodity": str(comm),
                            "state": str(st),
                            "market_count": int(len(grp)),
                            "median_price": round(float(grp["price"].median()), 2),
                            "min_price": round(float(grp["price"].min()), 2),
                            "max_price": round(float(grp["price"].max()), 2),
                            "recorded_date": latest_date,
                            "unit": f"INR / {unit}",
                            "pricetype": str(ptype),
                            "source": "WFP HDX India Food Price Bulletin",
                        }
                    )
        except Exception as exc:
            logger.warning("[HistoricalArchive] WFP load error: %s", exc)

    if os.path.exists(_AGMARKNET_CSV):
        try:
            df = pd.read_csv(_AGMARKNET_CSV, usecols=["commodity", "state", "district", "market", "date", "modal_price_t0", "price_spread_t0", "ret_7obs"])
            for comm, grp in df.groupby("commodity"):
                tail = grp.sort_values("date").tail(20)
                med = float(tail["modal_price_t0"].median())
                spread = float(tail["price_spread_t0"].median() or 100.0)
                ret = float(tail["ret_7obs"].median() or 0.0)
                agmarknet_latest.append(
                    {
                        "commodity": str(comm),
                        "state": str(tail.iloc[-1]["state"]),
                        "district": str(tail.iloc[-1]["district"]),
                        "market": str(tail.iloc[-1]["market"]),
                        "modal_price": round(med, 1),
                        "min_price": round(max(100.0, med - spread / 2.0), 1),
                        "max_price": round(med + spread / 2.0, 1),
                        "trend_pct": round(ret * 100.0, 2),
                        "recorded_date": str(tail["date"].max()),
                        "unit": "INR / Quintal (Historical Wholesale Archive)",
                        "pricetype": "Wholesale",
                        "source": "AGMARKNET Verified Historical Panel (2012–2017)",
                    }
                )
        except Exception as exc:
            logger.warning("[HistoricalArchive] AGMARKNET panel load error: %s", exc)

    return {
        "cotton": cotton_latest,
        "wfp": wfp_latest,
        "agmarknet": agmarknet_latest,
    }


class HistoricalArchiveService:
    """Clean read-only lookup across local verified datasets."""

    @classmethod
    def get_nearest_era5_history(cls, lat: float, lon: float, days_back: int = 14) -> Optional[Dict[str, Any]]:
        """
        Return recent daily historical records from the nearest ERA5-Land Indian agricultural hub.
        Never claims to be a live weather station or parcel gauge.
        """
        data = _load_era5_hubs()
        hubs = data.get("hubs") or []
        if not hubs:
            return None

        best_hub = min(
            hubs,
            key=lambda h: _haversine_km(lat, lon, float(h["latitude"]), float(h["longitude"])),
        )
        dist_km = _haversine_km(lat, lon, float(best_hub["latitude"]), float(best_hub["longitude"]))
        rows = (data.get("by_hub") or {}).get(str(best_hub["hub_id"]), [])
        if not rows:
            return None

        n_days = max(1, min(90, int(days_back)))
        sliced = rows[-n_days:]
        dates = [str(r["time"]) for r in sliced]
        tmax = [round(float(r["temperature_2m_max"]), 1) for r in sliced]
        tmin = [round(float(r["temperature_2m_min"]), 1) for r in sliced]
        rain = [round(float(r["precipitation_sum"]), 2) for r in sliced]
        et0 = [round(float(r["et0_fao_evapotranspiration"]), 2) for r in sliced]

        total_rain = round(sum(rain), 2)
        total_et0 = round(sum(et0), 2)
        avg_max = round(sum(tmax) / len(tmax), 1)

        return {
            "status": "HISTORICAL_ARCHIVE_HUB",
            "is_live": False,
            "data_type": "HISTORICAL_ARCHIVE",
            "information_type": "HISTORICAL",
            "confidence": "MODERATE" if dist_km <= 80.0 else "LOW",
            "source": (
                f"ERA5-Land Historical Reanalysis Hub — {best_hub['hub_name']}, "
                f"{best_hub['state']} ({dist_km} km from parcel)"
            ),
            "hub_name": str(best_hub["hub_name"]),
            "hub_state": str(best_hub["state"]),
            "distance_km": dist_km,
            "days_back": n_days,
            "period_start": dates[0],
            "period_end": dates[-1],
            "geographic_resolution": f"ERA5-Land grid (~9 km) at nearest hub ({dist_km} km away)",
            "summary": {
                "total_rainfall_mm": total_rain,
                "total_et0_mm": total_et0,
                "net_water_balance_mm": round(total_rain - total_et0, 2),
                "avg_daily_max_temp_c": avg_max,
            },
            "daily": {
                "dates": dates,
                "temp_max_c": tmax,
                "temp_min_c": tmin,
                "rainfall_mm": rain,
                "et0_mm": et0,
            },
            "limitations": (
                f"Live Open-Meteo Archive feed is temporarily unavailable; displaying the latest {n_days}-day "
                f"verified ERA5-Land archive ending {dates[-1]} from {best_hub['hub_name']} ({dist_km} km away). "
                "Local parcel rain showers can differ."
            ),
            "error_note": None,
        }

    @classmethod
    def get_market_reference(
        cls,
        commodity: Optional[str],
        state: Optional[str] = None,
        district: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Look up historical verified market references cleanly without confusing
        retail (INR/kg) and farm-gate wholesale (INR/quintal).
        """
        archives = _load_market_archives()
        q = (commodity or "").strip().lower()
        if not q:
            return None

        # 1. Verified 2025 Tamil Nadu Cotton Wholesale INR/Quintal
        if "cotton" in q and archives["cotton"]:
            rows = archives["cotton"]
            chosen = None
            if district:
                d_low = district.lower()
                chosen = next((r for r in rows if d_low in r["district"].lower()), None)
            chosen = chosen or rows[0]
            return {
                "tier_source": chosen["source"],
                "commodity": "Cotton",
                "wholesale_available": True,
                "modal_price_per_quintal": chosen["modal_price"],
                "min_price": chosen["min_price"],
                "max_price": chosen["max_price"],
                "trend_pct": chosen["trend_pct"],
                "recorded_date": chosen["recorded_date"],
                "state": chosen["state"],
                "district": chosen["district"],
                "retail_context": None,
                "freshness_note": f"Latest weekly APMC archive ({chosen['district']}, {chosen['recorded_date']})",
            }

        # 2. WFP HDX India recent retail price context (explicitly Retail INR/kg — never substituted for farm-gate wholesale)
        wfp_aliases = {
            "paddy": "Rice",
            "rice": "Rice",
            "wheat": "Wheat",
            "banana": "Bananas",
            "tomato": "Tomatoes",
            "onion": "Onions",
            "potato": "Potatoes",
            "moong": "Lentils (moong)",
            "urad": "Lentils (urad)",
        }
        wfp_target = None
        for key, val in wfp_aliases.items():
            if key in q:
                wfp_target = val
                break

        wfp_match = None
        if wfp_target and archives["wfp"]:
            candidates = [r for r in archives["wfp"] if r["commodity"].lower() == wfp_target.lower()]
            if state:
                st_match = [r for r in candidates if state.lower() in r["state"].lower()]
                if st_match:
                    candidates = st_match
            if candidates:
                avg_med = round(sum(c["median_price"] for c in candidates) / len(candidates), 2)
                wfp_match = {
                    "commodity": wfp_target,
                    "state": candidates[0]["state"],
                    "median_retail_price": avg_med,
                    "unit": candidates[0]["unit"],
                    "recorded_date": candidates[0]["recorded_date"],
                    "source": candidates[0]["source"],
                }

        # 3. AGMARKNET 2012-2017 Historical Wholesale Panel
        ag_aliases = {
            "paddy": "Rice",
            "rice": "Rice",
            "corn": "Maize",
            "maize": "Maize",
            "wheat": "Wheat",
            "soy": "Soyabean",
            "moong": "Green Gram Moong",
            "urad": "Black Gram Urd Beans",
        }
        ag_target = None
        for key, val in ag_aliases.items():
            if key in q:
                ag_target = val
                break

        ag_match = None
        if ag_target and archives["agmarknet"]:
            ag_match = next((r for r in archives["agmarknet"] if r["commodity"].lower() == ag_target.lower()), None)

        if not wfp_match and not ag_match:
            return None

        return {
            "tier_source": (wfp_match["source"] if wfp_match else ag_match["source"]),
            "commodity": commodity,
            "wholesale_available": False,
            "retail_context": wfp_match,
            "historical_wholesale_panel": ag_match,
            "recorded_date": (wfp_match["recorded_date"] if wfp_match else ag_match["recorded_date"]),
            "freshness_note": (
                f"WFP Retail Consumer Benchmark ({wfp_match['recorded_date']}: Rs {wfp_match['median_retail_price']}/{wfp_match['unit'].split('/')[-1].strip()})"
                if wfp_match
                else f"AGMARKNET archive ending {ag_match['recorded_date']} (outdated wholesale baseline)"
            ),
        }
