"""Live Agricultural Market Prices API endpoints backed by data.gov.in."""

from typing import List, Optional

from fastapi import APIRouter, Query

from ..schemas.common import APIResponse
from ..schemas.market_prices import (
    MarketCompareData,
    MarketFiltersData,
    MarketHistoryData,
    MarketPricesData,
)
from ..services.market_prices_service import (
    DEFAULT_COMMODITY,
    DEFAULT_STATE,
    compare_markets,
    fetch_market_history,
    fetch_market_prices,
    get_market_filters,
)

router = APIRouter(prefix="/market-prices", tags=["Market Prices"])


@router.get(
    "",
    response_model=APIResponse[MarketPricesData],
    summary="Fetch live AGMARKNET mandi prices via data.gov.in",
)
async def get_market_prices(
    state: Optional[str] = Query(default=DEFAULT_STATE),
    commodity: Optional[str] = Query(default=DEFAULT_COMMODITY),
    district: Optional[str] = Query(default=None),
    market: Optional[str] = Query(default=None),
    variety: Optional[str] = Query(default=None),
    arrival_date: Optional[str] = Query(
        default=None,
        description="Optional reporting date filter (YYYY-MM-DD or DD/MM/YYYY).",
    ),
    sort_by: str = Query(default="modal_price"),
    sort_order: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
) -> APIResponse[MarketPricesData]:
    """Return real AGMARKNET mandi prices or an honest status when unavailable."""
    data = await fetch_market_prices(
        state=state,
        commodity=commodity,
        district=district,
        market=market,
        variety=variety,
        arrival_date=arrival_date,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )
    return APIResponse(
        status="success",
        message=data.message,
        data=data,
    )


@router.get(
    "/filters",
    response_model=APIResponse[MarketFiltersData],
    summary="List default filter values and whether live mandi API key is configured",
)
async def market_price_filters() -> APIResponse[MarketFiltersData]:
    """Return states, commodities, defaults, and backend configuration status."""
    data = get_market_filters()
    return APIResponse(
        status="success",
        message="Market filter options loaded.",
        data=data,
    )


@router.get(
    "/compare",
    response_model=APIResponse[MarketCompareData],
    summary="Compare official modal prices across markets",
)
async def compare_market_prices(
    state: str = Query(default=DEFAULT_STATE),
    commodity: str = Query(default=DEFAULT_COMMODITY),
    variety: Optional[str] = Query(default=None),
    arrival_date: Optional[str] = Query(default=None),
    markets: Optional[str] = Query(
        default=None,
        description="Optional comma-separated market names to compare.",
    ),
) -> APIResponse[MarketCompareData]:
    """Return multi-market price comparison data from official records."""
    market_list: Optional[List[str]] = None
    if markets:
        market_list = [m.strip() for m in markets.split(",") if m.strip()]

    data = await compare_markets(
        state=state,
        commodity=commodity,
        variety=variety,
        arrival_date=arrival_date,
        markets=market_list,
    )
    return APIResponse(
        status="success",
        message=data.message,
        data=data,
    )


@router.get(
    "/history",
    response_model=APIResponse[MarketHistoryData],
    summary="Fetch multi-day historical price trend if officially available",
)
async def market_price_history(
    state: str = Query(default=DEFAULT_STATE),
    commodity: str = Query(default=DEFAULT_COMMODITY),
    market: Optional[str] = Query(default=None),
    variety: Optional[str] = Query(default=None),
    days: int = Query(default=7, ge=1, le=90),
) -> APIResponse[MarketHistoryData]:
    """Return real dated price history, or honestly report unavailability."""
    data = await fetch_market_history(
        state=state,
        commodity=commodity,
        market=market,
        variety=variety,
        days=days,
    )
    return APIResponse(
        status="success",
        message=data.message,
        data=data,
    )
