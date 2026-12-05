import logging
import os
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger("geopulse.agmarknet")

# Dataset selected from the user's official data.gov.in catalogue page.
DATA_GOV_IN_RESOURCE_ID = "35985678-0d79-46b4-9ed6-6f13308a1d24"
DATA_GOV_IN_BASE_URL = f"https://api.data.gov.in/resource/{DATA_GOV_IN_RESOURCE_ID}"


def _value(record: Dict[str, Any], *names: str) -> Any:
    """Read a documented data.gov.in field without inventing a replacement."""
    for name in names:
        value = record.get(name)
        if value is not None and str(value).strip() != "":
            return value
    return None


def _number(value: Any) -> Optional[float]:
    try:
        if value is None or str(value).strip() == "":
            return None
        number = float(str(value).replace(",", "").strip())
        return number if number >= 0 else None
    except (TypeError, ValueError):
        return None


class AgmarknetAdapter:
    """Read current APMC prices from the official data.gov.in resource.

    No API key means no data. Upstream errors, empty responses, or incomplete
    records are reported as unavailable; no benchmark prices or trends are
    fabricated as a fallback.
    """

    @staticmethod
    def _usable_key(raw: Optional[str]) -> str:
        val = (raw or "").strip()
        if not val or val.lower().startswith(("your_", "replace_", "sample")):
            return ""
        return val

    def __init__(self):
        self.api_key = (
            self._usable_key(os.getenv("AGMARKNET_API_KEY"))
            or self._usable_key(os.getenv("DATA_GOV_IN_API_KEY"))
        )

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    def get_mandi_prices(
        self,
        commodity: Optional[str] = None,
        district: Optional[str] = None,
        state: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        if not self.is_configured:
            return []

        params: Dict[str, Any] = {
            "api-key": self.api_key,
            "format": "json",
            "limit": 100,
            "offset": 0,
        }
        if state:
            params["filters[State]"] = state
        if district:
            params["filters[District]"] = district
        if commodity:
            params["filters[Commodity]"] = commodity

        try:
            response = httpx.get(DATA_GOV_IN_BASE_URL, params=params, timeout=10.0)
            response.raise_for_status()
            payload = response.json()
            records = payload.get("records", []) if isinstance(payload, dict) else []
            if not isinstance(records, list):
                return []

            verified: List[Dict[str, Any]] = []
            for record in records:
                if not isinstance(record, dict):
                    continue

                state_value = _value(record, "state", "State")
                district_value = _value(record, "district", "District")
                market_value = _value(record, "market", "Market")
                commodity_value = _value(record, "commodity", "Commodity")
                arrival_date = _value(record, "arrival_date", "Arrival_Date", "arrival date")
                minimum = _number(_value(record, "min_price", "Min_Price"))
                maximum = _number(_value(record, "max_price", "Max_Price"))
                modal = _number(_value(record, "modal_price", "Modal_Price"))

                # A price row is useful only when its identity, date and all
                # three reported prices are actually present and consistent.
                if not all((state_value, district_value, market_value, commodity_value, arrival_date)):
                    continue
                if minimum is None or maximum is None or modal is None:
                    continue
                if not minimum <= modal <= maximum:
                    continue

                verified.append({
                    "state": str(state_value),
                    "district": str(district_value),
                    "market": str(market_value),
                    "commodity": str(commodity_value),
                    "variety": _value(record, "variety", "Variety"),
                    "modal_price_per_quintal": modal,
                    "min_price": minimum,
                    "max_price": maximum,
                    "arrival_date": str(arrival_date),
                    # Trend requires a comparison with a previous verified
                    # observation; the single-row feed does not provide one.
                    "price_change": None,
                    "trend": None,
                    "is_live": True,
                    "data_status": "LIVE_UPSTREAM_SUCCESS",
                    "status_note": "Reported by the official data.gov.in mandi-price dataset.",
                    "provenance": f"data.gov.in resource {DATA_GOV_IN_RESOURCE_ID}",
                })
            return verified
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            logger.warning("AGMARKNET upstream unavailable: %s", type(exc).__name__)
            return []
        except Exception:
            logger.exception("Unexpected AGMARKNET adapter failure")
            return []

    def get_status(self) -> Dict[str, Any]:
        configured = self.is_configured
        return {
            "provider": "AGMARKNET / data.gov.in",
            "portal_url": "https://agmarknet.gov.in/",
            "dataset_url": f"https://www.data.gov.in/resource/{DATA_GOV_IN_RESOURCE_ID}",
            "resource_id": DATA_GOV_IN_RESOURCE_ID,
            "is_configured": configured,
            "data_mode": "LIVE_DATA_GOV_IN" if configured else "UNAVAILABLE",
            "live_feed_status": "CONFIGURED_NOT_YET_VERIFIED" if configured else "NOT_CONFIGURED",
            "status_note": (
                "A live API response is required before prices are displayed."
                if configured else
                "Configure a valid data.gov.in API key to retrieve current mandi prices."
            ),
        }
