"""Live AGMARKNET mandi price adapter backed by official data.gov.in API.

Security & Honesty Rules:
- Reads DATA_GOV_API_KEY (or alias DATA_GOV_IN_API_KEY) strictly on the backend
  (never returned, exposed, or logged).
- Never fabricates, randomizes, or hardcodes fallback market prices.
- Distinguishes missing values (None) from genuine zero prices (0.0).
- Paginates cleanly across data.gov.in's per-request record cap (observed: 10 rows/call)
  so all genuine matching records are returned.
"""

import asyncio
import logging
import statistics
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

import httpx

from ..core.config import Settings, settings as default_settings
from ..schemas.market_prices import (
    MarketCompareData,
    MarketCompareItem,
    MarketFiltersData,
    MarketHistoryData,
    MarketHistoryPoint,
    MarketPriceRecord,
    MarketPricesData,
    PriceSummary,
)

logger = logging.getLogger(__name__)

SOURCE_NAME = "Government of India — AGMARKNET / data.gov.in"
SOURCE_PORTAL_URL = "https://data.gov.in/resource/current-daily-price-various-commodities-various-markets-mandi"
PRICE_UNIT = "INR per Quintal"
MAX_FETCH_RECORDS = 100
REQUEST_PAGE_LIMIT = 100

MARKET_DISCLAIMER = (
    "Prices are official daily mandi arrivals reported by the Government of India via AGMARKNET "
    "(data.gov.in) in INR per Quintal (100 kg). Actual realized prices vary by market, variety, "
    "grade, moisture, transport cost, hamali, commission, and date. Verify directly at the mandi before selling."
)

DEFAULT_STATE = "Telangana"
DEFAULT_COMMODITY = "Tomato"

MAJOR_STATES = [
    "Telangana",
    "Andhra Pradesh",
    "Maharashtra",
    "Karnataka",
    "Tamil Nadu",
    "Madhya Pradesh",
    "Gujarat",
    "Uttar Pradesh",
    "Rajasthan",
    "Punjab",
    "Haryana",
    "West Bengal",
    "Odisha",
    "Keralam",
    "Bihar",
    "Chhattisgarh",
]

MAJOR_COMMODITIES = [
    "Tomato",
    "Onion",
    "Potato",
    "Green Chilli",
    "Dry Chillies",
    "Paddy(Common)",
    "Paddy(Fine/Superfine/Grade A)",
    "Rice",
    "Cotton",
    "Maize",
    "Turmeric",
    "Brinjal",
    "Cabbage",
    "Cauliflower",
    "Banana",
    "Groundnut",
    "Bengal Gram(Gram)(Whole)",
]

ALLOWED_SORT_FIELDS = {
    "arrival_date",
    "market",
    "district",
    "variety",
    "min_price",
    "max_price",
    "modal_price",
}


class _InvalidApiKeyError(Exception):
    """Raised on HTTP 401/403 from data.gov.in."""


class _RateLimitError(Exception):
    """Raised on HTTP 429 from data.gov.in."""


@dataclass
class _CacheEntry:
    records: List[MarketPriceRecord]
    fetched_at_iso: str
    source_updated_date: Optional[str]
    stored_monotonic: float


# In-memory cache keyed by normalized query filters (never stores API keys).
_MARKET_CACHE: Dict[str, _CacheEntry] = {}


def clear_market_cache() -> None:
    """Clear the in-memory mandi price cache (used by unit tests)."""
    _MARKET_CACHE.clear()


def _parse_float(value: object) -> Optional[float]:
    """Parse numeric price preserving genuine 0.0 distinctly from unavailable (None)."""
    if value is None or isinstance(value, bool):
        return None
    text = str(value).strip().replace(",", "")
    if not text or text.lower() in ("na", "n/a", "null", "none", "-", "nil"):
        return None
    try:
        parsed = float(text)
    except ValueError:
        return None
    if parsed < 0:
        return None
    return round(parsed, 2)


def _parse_arrival_date(raw_date: str) -> Optional[datetime]:
    text = (raw_date or "").strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def _to_api_date_format(raw_date: Optional[str]) -> Optional[str]:
    """Convert YYYY-MM-DD (or DD-MM-YYYY) date filter to data.gov.in DD/MM/YYYY format."""
    if not raw_date or not raw_date.strip():
        return None
    parsed = _parse_arrival_date(raw_date)
    if parsed is None:
        return raw_date.strip()
    return parsed.strftime("%d/%m/%Y")


def _normalize_record(raw: Dict[str, object]) -> Optional[MarketPriceRecord]:
    state = str(raw.get("state") or "").strip()
    market = str(raw.get("market") or "").strip()
    commodity = str(raw.get("commodity") or "").strip()
    if not (state and market and commodity):
        return None

    grade_val = str(raw.get("grade") or "").strip()
    # Note: resource 9ef84268-d588-465a-a308-a864a43d0070 does not publish arrival_quantity;
    # keep None unless upstream genuinely supplies it.
    arrival_qty = str(raw.get("arrival_quantity") or raw.get("arrivals_in_qtl") or "").strip()

    return MarketPriceRecord(
        state=state,
        district=str(raw.get("district") or "").strip() or "N/A",
        market=market,
        commodity=commodity,
        variety=str(raw.get("variety") or "").strip() or "Other",
        grade=grade_val or None,
        arrival_date=str(raw.get("arrival_date") or "").strip() or "Unknown",
        min_price=_parse_float(raw.get("min_price")),
        max_price=_parse_float(raw.get("max_price")),
        modal_price=_parse_float(raw.get("modal_price")),
        arrival_quantity=arrival_qty or None,
        unit=PRICE_UNIT,
        source=SOURCE_NAME,
    )


def _compute_summary(records: List[MarketPriceRecord]) -> PriceSummary:
    mins = [r.min_price for r in records if r.min_price is not None]
    maxs = [r.max_price for r in records if r.max_price is not None]
    modals = [r.modal_price for r in records if r.modal_price is not None]

    dated: List[Tuple[datetime, str]] = []
    for r in records:
        parsed = _parse_arrival_date(r.arrival_date)
        if parsed is not None:
            dated.append((parsed, r.arrival_date))
    latest_date = max(dated, key=lambda pair: pair[0])[1] if dated else (
        records[0].arrival_date if records else None
    )

    return PriceSummary(
        min_price=round(min(mins), 2) if mins else None,
        max_price=round(max(maxs), 2) if maxs else None,
        modal_price=round(float(statistics.median(modals)), 2) if modals else None,
        unit=PRICE_UNIT,
        latest_arrival_date=latest_date,
    )


def _sort_records(
    records: List[MarketPriceRecord],
    sort_by: str,
    sort_order: str,
) -> List[MarketPriceRecord]:
    field = sort_by if sort_by in ALLOWED_SORT_FIELDS else "modal_price"
    reverse = (sort_order or "desc").strip().lower() == "desc"

    def key_fn(rec: MarketPriceRecord):
        if field == "arrival_date":
            dt = _parse_arrival_date(rec.arrival_date)
            return (dt is None, dt or datetime.min)
        val = getattr(rec, field)
        if isinstance(val, str):
            return (False, val.lower())
        return (False, float(val))

    non_missing = [r for r in records if getattr(r, field) is not None]
    missing = [r for r in records if getattr(r, field) is None]
    non_missing.sort(key=key_fn, reverse=reverse)
    return non_missing + missing


def _cache_key(
    state: Optional[str],
    commodity: Optional[str],
    district: Optional[str],
    market: Optional[str],
    variety: Optional[str],
    arrival_date: Optional[str],
) -> str:
    return "|".join(
        (part or "").strip().lower()
        for part in (state, commodity, district, market, variety, arrival_date)
    )


def _api_key_value(cfg: Settings) -> str:
    """Read DATA_GOV_API_KEY first, then optional fallback alias DATA_GOV_IN_API_KEY."""
    primary = (cfg.DATA_GOV_API_KEY or "").strip().strip('"').strip("'")
    if primary:
        return primary
    return (cfg.DATA_GOV_IN_API_KEY or "").strip().strip('"').strip("'")


async def _fetch_page(
    client: httpx.AsyncClient,
    url: str,
    params: Dict[str, str],
) -> Tuple[List[Dict[str, object]], int, Optional[str]]:
    """Fetch a single paginated batch from data.gov.in with retry on transient errors."""
    last_exc: Optional[Exception] = None
    max_attempts = 2
    for attempt in range(max_attempts):
        try:
            response = await client.get(url, params=params)
            if response.status_code in (401, 403):
                raise _InvalidApiKeyError("Unauthorized or forbidden.")
            if response.status_code == 429:
                if attempt + 1 < max_attempts:
                    await asyncio.sleep(0.5)
                    continue
                raise _RateLimitError("Rate limit exceeded.")
            if response.status_code >= 500:
                raise httpx.HTTPStatusError(
                    f"Upstream returned HTTP {response.status_code}",
                    request=response.request,
                    response=response,
                )
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict):
                raise ValueError("Unexpected response format from data.gov.in.")
            raw_records = payload.get("records")
            if not isinstance(raw_records, list):
                raise ValueError("Missing records list in data.gov.in response.")
            total = int(payload.get("total") or len(raw_records))
            updated_date = str(payload.get("updated_date")).strip() if payload.get("updated_date") else None
            return [item for item in raw_records if isinstance(item, dict)], total, updated_date
        except (_InvalidApiKeyError, _RateLimitError):
            raise
        except (httpx.RequestError, httpx.HTTPStatusError, ValueError) as exc:
            last_exc = exc
            # Log error type only; NEVER log URL query params containing api-key.
            logger.warning(
                "data.gov.in page fetch attempt %d/%d failed (%s)",
                attempt + 1,
                max_attempts,
                type(exc).__name__,
            )
            if attempt + 1 < max_attempts:
                await asyncio.sleep(0.3)

    assert last_exc is not None
    raise last_exc


async def _fetch_from_data_gov_in(
    *,
    cfg: Settings,
    state: Optional[str],
    commodity: Optional[str],
    district: Optional[str],
    market: Optional[str],
    variety: Optional[str],
    arrival_date: Optional[str],
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> Tuple[List[MarketPriceRecord], Optional[str]]:
    """Fetch all matching records across offset pages (capped safely at MAX_FETCH_RECORDS)."""
    api_key = _api_key_value(cfg)
    base_url = cfg.DATA_GOV_IN_BASE_URL.rstrip("/")
    resource_id = cfg.DATA_GOV_IN_MANDI_RESOURCE_ID.strip()
    url = f"{base_url}/{resource_id}"

    base_params: Dict[str, str] = {
        "api-key": api_key,
        "format": "json",
        "limit": str(REQUEST_PAGE_LIMIT),
    }
    if state and state.strip():
        base_params["filters[state]"] = state.strip()
    if commodity and commodity.strip():
        base_params["filters[commodity]"] = commodity.strip()
    if district and district.strip():
        base_params["filters[district]"] = district.strip()
    if market and market.strip():
        base_params["filters[market]"] = market.strip()
    if variety and variety.strip():
        base_params["filters[variety]"] = variety.strip()
    api_date = _to_api_date_format(arrival_date)
    if api_date:
        base_params["filters[arrival_date]"] = api_date

    headers = {
        "Accept": "application/json",
        "User-Agent": "KisanAI/1.0",
    }

    normalized: List[MarketPriceRecord] = []
    source_updated_date: Optional[str] = None
    offset = 0

    async with httpx.AsyncClient(
        timeout=httpx.Timeout(cfg.MARKET_PRICES_TIMEOUT_SECONDS, connect=10.0),
        headers=headers,
        transport=transport,
    ) as client:
        while offset < MAX_FETCH_RECORDS:
            page_params = dict(base_params)
            page_params["offset"] = str(offset)
            raw_batch, total_available, updated_date = await _fetch_page(client, url, page_params)
            if updated_date and not source_updated_date:
                source_updated_date = updated_date
            if not raw_batch:
                break

            for item in raw_batch:
                rec = _normalize_record(item)
                if rec is not None:
                    normalized.append(rec)

            offset += len(raw_batch)
            if offset >= total_available or len(normalized) >= MAX_FETCH_RECORDS:
                break

    return normalized[:MAX_FETCH_RECORDS], source_updated_date


def get_market_filters(cfg: Optional[Settings] = None) -> MarketFiltersData:
    """Return supported filter options and whether the backend API key is configured."""
    active_cfg = cfg or default_settings
    return MarketFiltersData(
        api_configured=bool(_api_key_value(active_cfg)),
        states=list(MAJOR_STATES),
        commodities=list(MAJOR_COMMODITIES),
        default_state=DEFAULT_STATE,
        default_commodity=DEFAULT_COMMODITY,
    )


def _filter_records_locally(
    records: List[MarketPriceRecord],
    *,
    district: Optional[str],
    market: Optional[str],
    variety: Optional[str],
    arrival_date: Optional[str],
) -> List[MarketPriceRecord]:
    result = records
    if district and district.strip():
        d_low = district.strip().lower()
        result = [r for r in result if r.district.lower() == d_low]
    if market and market.strip():
        m_low = market.strip().lower()
        result = [r for r in result if r.market.lower() == m_low]
    if variety and variety.strip():
        v_low = variety.strip().lower()
        result = [r for r in result if r.variety.lower() == v_low]
    api_date = _to_api_date_format(arrival_date)
    if api_date:
        result = [r for r in result if r.arrival_date == api_date]
    return result


async def _get_records_with_cache(
    *,
    cfg: Settings,
    state: Optional[str],
    commodity: Optional[str],
    district: Optional[str],
    market: Optional[str],
    variety: Optional[str],
    arrival_date: Optional[str],
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> Tuple[str, str, List[MarketPriceRecord], bool, Optional[str], Optional[str]]:
    """Return (status, message, records, is_cached, fetched_at_iso, source_updated_date).

    Reuses a fresh (state, commodity) cache when filtering by district, market,
    variety, or arrival_date to prevent hitting data.gov.in HTTP 429 rate limits.
    """
    if not _api_key_value(cfg):
        return (
            "api_key_missing",
            (
                "Live mandi prices require DATA_GOV_API_KEY configured in backend/.env. "
                "No sample or hardcoded prices are shown."
            ),
            [],
            False,
            None,
            None,
        )

    ttl = cfg.MARKET_PRICES_CACHE_TTL_SECONDS
    now_mono = time.monotonic()

    # Check exact cache first, then reusable (state, commodity) parent cache.
    exact_key = _cache_key(state, commodity, district, market, variety, arrival_date)
    base_key = _cache_key(state, commodity, None, None, None, None)

    has_subfilter = any(
        x and x.strip() for x in (district, market, variety, arrival_date)
    )
    cached_base = _MARKET_CACHE.get(base_key)
    if (
        has_subfilter
        and cached_base
        and ttl > 0
        and (now_mono - cached_base.stored_monotonic) <= ttl
        and len(cached_base.records) < MAX_FETCH_RECORDS
    ):
        filtered = _filter_records_locally(
            cached_base.records,
            district=district,
            market=market,
            variety=variety,
            arrival_date=arrival_date,
        )
        return (
            "ok" if filtered else "empty",
            (
                f"Filtered {len(filtered)} official record(s) from cached data.gov.in response fetched at {cached_base.fetched_at_iso}."
                if filtered
                else "No official mandi records matched the selected filters."
            ),
            filtered,
            True,
            cached_base.fetched_at_iso,
            cached_base.source_updated_date,
        )

    key = exact_key
    cached = _MARKET_CACHE.get(key)

    if cached and ttl > 0 and (now_mono - cached.stored_monotonic) <= ttl:
        return (
            "ok" if cached.records else "empty",
            (
                f"Showing cached official data.gov.in prices fetched at {cached.fetched_at_iso}."
                if cached.records
                else "No official mandi records were reported for the selected filters."
            ),
            cached.records,
            True,
            cached.fetched_at_iso,
            cached.source_updated_date,
        )

    try:
        records, source_updated_date = await _fetch_from_data_gov_in(
            cfg=cfg,
            state=state,
            commodity=commodity,
            district=district,
            market=market,
            variety=variety,
            arrival_date=arrival_date,
            transport=transport,
        )
        fetched_at_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        if ttl > 0:
            _MARKET_CACHE[key] = _CacheEntry(
                records=records,
                fetched_at_iso=fetched_at_iso,
                source_updated_date=source_updated_date,
                stored_monotonic=now_mono,
            )
        if not records:
            return (
                "empty",
                "No official mandi price records were reported for the selected filters.",
                [],
                False,
                fetched_at_iso,
                source_updated_date,
            )
        return (
            "ok",
            f"Loaded {len(records)} official mandi price record(s) from data.gov.in.",
            records,
            False,
            fetched_at_iso,
            source_updated_date,
        )
    except _InvalidApiKeyError:
        return (
            "invalid_api_key",
            "The configured DATA_GOV_API_KEY was rejected by data.gov.in (HTTP 401/403). Please verify your key in backend/.env.",
            [],
            False,
            None,
            None,
        )
    except _RateLimitError:
        if cached and cached.records:
            return (
                "cached_fallback",
                (
                    "data.gov.in rate limit reached (HTTP 429). Showing last fetched official prices "
                    f"from {cached.fetched_at_iso} (see original arrival_date in each row)."
                ),
                cached.records,
                True,
                cached.fetched_at_iso,
                cached.source_updated_date,
            )
        return (
            "rate_limited",
            "data.gov.in API rate limit reached (HTTP 429). Please wait a moment and retry.",
            [],
            False,
            None,
            None,
        )
    except Exception:
        if cached and cached.records:
            return (
                "cached_fallback",
                (
                    "data.gov.in is temporarily unreachable. Showing last fetched official prices "
                    f"from {cached.fetched_at_iso} (see original arrival_date in each row)."
                ),
                cached.records,
                True,
                cached.fetched_at_iso,
                cached.source_updated_date,
            )
        return (
            "source_unavailable",
            "Official data.gov.in mandi price service is currently unreachable. Please try again shortly.",
            [],
            False,
            None,
            None,
        )


async def fetch_market_prices(
    *,
    state: Optional[str] = DEFAULT_STATE,
    commodity: Optional[str] = DEFAULT_COMMODITY,
    district: Optional[str] = None,
    market: Optional[str] = None,
    variety: Optional[str] = None,
    arrival_date: Optional[str] = None,
    sort_by: str = "modal_price",
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 25,
    cfg: Optional[Settings] = None,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> MarketPricesData:
    """Fetch, sort, summarize, and paginate real AGMARKNET mandi price records."""
    active_cfg = cfg or default_settings
    (
        status,
        message,
        all_records,
        is_cached,
        fetched_at,
        source_updated_date,
    ) = await _get_records_with_cache(
        cfg=active_cfg,
        state=state,
        commodity=commodity,
        district=district,
        market=market,
        variety=variety,
        arrival_date=arrival_date,
        transport=transport,
    )

    sorted_records = _sort_records(all_records, sort_by, sort_order) if all_records else []
    safe_page_size = max(1, min(page_size, 100))
    safe_page = max(1, page)
    start = (safe_page - 1) * safe_page_size
    end = start + safe_page_size
    page_records = sorted_records[start:end]

    available_districts = sorted({r.district for r in all_records if r.district and r.district != "N/A"})
    available_markets = sorted({r.market for r in all_records if r.market})
    available_varieties = sorted({r.variety for r in all_records if r.variety})

    return MarketPricesData(
        status=status,  # type: ignore[arg-type]
        message=message,
        source_name=SOURCE_NAME,
        source_url=SOURCE_PORTAL_URL,
        resource_id=active_cfg.DATA_GOV_IN_MANDI_RESOURCE_ID,
        is_cached=is_cached,
        fetched_at=fetched_at,
        source_updated_date=source_updated_date,
        records=page_records,
        total_records=len(all_records),
        page=safe_page,
        page_size=safe_page_size,
        summary=_compute_summary(all_records) if all_records else PriceSummary(),
        available_districts=available_districts,
        available_markets=available_markets,
        available_varieties=available_varieties,
        disclaimer=MARKET_DISCLAIMER,
    )


async def compare_markets(
    *,
    state: str = DEFAULT_STATE,
    commodity: str = DEFAULT_COMMODITY,
    variety: Optional[str] = None,
    arrival_date: Optional[str] = None,
    markets: Optional[List[str]] = None,
    cfg: Optional[Settings] = None,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> MarketCompareData:
    """Compare real reported modal prices across markets for one state and commodity."""
    active_cfg = cfg or default_settings
    status, message, all_records, _, _, _ = await _get_records_with_cache(
        cfg=active_cfg,
        state=state,
        commodity=commodity,
        district=None,
        market=None,
        variety=variety,
        arrival_date=arrival_date,
        transport=transport,
    )

    if markets:
        selected = {m.strip().lower() for m in markets if m.strip()}
        filtered = [r for r in all_records if r.market.lower() in selected]
    else:
        filtered = all_records

    best_by_key: Dict[Tuple[str, str], MarketPriceRecord] = {}
    for rec in filtered:
        key = (rec.market.lower(), rec.variety.lower())
        existing = best_by_key.get(key)
        if existing is None:
            best_by_key[key] = rec
            continue
        cur_dt = _parse_arrival_date(rec.arrival_date) or datetime.min
        old_dt = _parse_arrival_date(existing.arrival_date) or datetime.min
        if cur_dt >= old_dt:
            best_by_key[key] = rec

    ordered = sorted(
        best_by_key.values(),
        key=lambda r: (r.modal_price is None, -(r.modal_price or 0.0), r.market.lower()),
    )

    items = [
        MarketCompareItem(
            market=r.market,
            district=r.district,
            variety=r.variety,
            min_price=r.min_price,
            max_price=r.max_price,
            modal_price=r.modal_price,
            arrival_date=r.arrival_date,
            unit=r.unit,
        )
        for r in ordered[:15]
    ]

    return MarketCompareData(
        status=status,  # type: ignore[arg-type]
        message=message,
        state=state,
        commodity=commodity,
        items=items,
        disclaimer=MARKET_DISCLAIMER,
    )


async def fetch_market_history(
    *,
    state: str = DEFAULT_STATE,
    commodity: str = DEFAULT_COMMODITY,
    market: Optional[str] = None,
    variety: Optional[str] = None,
    days: int = 7,
    cfg: Optional[Settings] = None,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> MarketHistoryData:
    """Return real dated price history only when multiple distinct reporting dates exist."""
    active_cfg = cfg or default_settings
    safe_days = 30 if days >= 30 else 7

    status, message, all_records, _, _, _ = await _get_records_with_cache(
        cfg=active_cfg,
        state=state,
        commodity=commodity,
        district=None,
        market=market,
        variety=variety,
        arrival_date=None,
        transport=transport,
    )

    if status in ("api_key_missing", "invalid_api_key", "rate_limited", "source_unavailable"):
        return MarketHistoryData(
            status=status,  # type: ignore[arg-type]
            message=message,
            days_requested=safe_days,
            points=[],
            source_name=SOURCE_NAME,
            disclaimer=MARKET_DISCLAIMER,
        )

    by_date: Dict[str, List[MarketPriceRecord]] = {}
    for rec in all_records:
        by_date.setdefault(rec.arrival_date, []).append(rec)

    distinct_dates = sorted(
        by_date.keys(),
        key=lambda d: _parse_arrival_date(d) or datetime.min,
    )
    points: List[MarketHistoryPoint] = []
    for date_str in distinct_dates[-safe_days:]:
        day_recs = by_date[date_str]
        mins = [r.min_price for r in day_recs if r.min_price is not None]
        maxs = [r.max_price for r in day_recs if r.max_price is not None]
        modals = [r.modal_price for r in day_recs if r.modal_price is not None]
        points.append(
            MarketHistoryPoint(
                arrival_date=date_str,
                min_price=round(min(mins), 2) if mins else None,
                max_price=round(max(maxs), 2) if maxs else None,
                modal_price=round(float(statistics.median(modals)), 2) if modals else None,
                market=market or f"{len(day_recs)} record(s)",
            )
        )

    if len(points) < 2:
        return MarketHistoryData(
            status="historical_unavailable",
            message=(
                f"Historical {safe_days}-day series is unavailable from the official AGMARKNET "
                "Current Daily Price feed (resource 9ef84268-d588-465a-a308-a864a43d0070), which "
                "reports only the latest single arrival date. No synthetic trend data is generated."
            ),
            days_requested=safe_days,
            points=points,
            source_name=SOURCE_NAME,
            disclaimer=MARKET_DISCLAIMER,
        )

    return MarketHistoryData(
        status="ok",
        message=f"Showing {len(points)} official reporting date(s) returned by data.gov.in.",
        days_requested=safe_days,
        points=points,
        source_name=SOURCE_NAME,
        disclaimer=MARKET_DISCLAIMER,
    )
