"""Pydantic schemas for KisanAI Live Agricultural Market Prices endpoints."""

from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

MarketStatus = Literal[
    "ok",
    "cached_fallback",
    "api_key_missing",
    "invalid_api_key",
    "rate_limited",
    "source_unavailable",
    "empty",
]


class MarketPriceRecord(BaseModel):
    """Normalized AGMARKNET / data.gov.in mandi price record."""

    model_config = ConfigDict(extra="forbid")

    state: str
    district: str
    market: str
    commodity: str
    variety: str
    grade: Optional[str] = None
    arrival_date: str
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    modal_price: Optional[float] = None
    arrival_quantity: Optional[str] = None
    unit: str
    source: str


class PriceSummary(BaseModel):
    """Aggregate summary computed strictly from returned real records."""

    model_config = ConfigDict(extra="forbid")

    min_price: Optional[float] = None
    max_price: Optional[float] = None
    modal_price: Optional[float] = None
    unit: str = "INR per Quintal"
    latest_arrival_date: Optional[str] = None


class MarketPricesData(BaseModel):
    """Response payload for GET /api/v1/market-prices."""

    model_config = ConfigDict(extra="forbid")

    status: MarketStatus
    message: str
    source_name: str
    source_url: str
    resource_id: str
    is_cached: bool = False
    fetched_at: Optional[str] = None
    source_updated_date: Optional[str] = None
    records: List[MarketPriceRecord] = Field(default_factory=list)
    total_records: int = 0
    page: int = 1
    page_size: int = 25
    summary: PriceSummary = Field(default_factory=PriceSummary)
    available_districts: List[str] = Field(default_factory=list)
    available_markets: List[str] = Field(default_factory=list)
    available_varieties: List[str] = Field(default_factory=list)
    disclaimer: str


class MarketFiltersData(BaseModel):
    """Available filter choices returned honestly from config/cache."""

    model_config = ConfigDict(extra="forbid")

    api_configured: bool
    states: List[str]
    commodities: List[str]
    default_state: str
    default_commodity: str


class MarketCompareItem(BaseModel):
    """Single market modal price comparison point."""

    model_config = ConfigDict(extra="forbid")

    market: str
    district: str
    variety: str
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    modal_price: Optional[float] = None
    arrival_date: str
    unit: str


class MarketCompareData(BaseModel):
    """Response payload for GET /api/v1/market-prices/compare."""

    model_config = ConfigDict(extra="forbid")

    status: MarketStatus
    message: str
    state: str
    commodity: str
    items: List[MarketCompareItem] = Field(default_factory=list)
    disclaimer: str


class MarketHistoryPoint(BaseModel):
    """Single real dated mandi price point."""

    model_config = ConfigDict(extra="forbid")

    arrival_date: str
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    modal_price: Optional[float] = None
    market: str


class MarketHistoryData(BaseModel):
    """Response payload for GET /api/v1/market-prices/history."""

    model_config = ConfigDict(extra="forbid")

    status: Literal[
        "ok",
        "historical_unavailable",
        "api_key_missing",
        "invalid_api_key",
        "rate_limited",
        "source_unavailable",
    ]
    message: str
    days_requested: int
    points: List[MarketHistoryPoint] = Field(default_factory=list)
    source_name: str
    disclaimer: str
