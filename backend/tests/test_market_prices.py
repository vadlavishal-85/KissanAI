"""Offline unit and API tests for KisanAI Market Prices module."""

import asyncio
import json

import httpx
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import app
from backend.app.services import market_prices_service as mps

client = TestClient(app)


def _mock_records_single_day():
    return {
        "total": 3,
        "updated_date": "2026-12-28T16:01:08Z",
        "records": [
            {
                "state": "Telangana",
                "district": "Hyderabad",
                "market": "Bowenpally",
                "commodity": "Tomato",
                "variety": "Local",
                "grade": "FAQ",
                "arrival_date": "28/12/2026",
                "min_price": "1200",
                "max_price": "2200",
                "modal_price": "1800",
            },
            {
                "state": "Telangana",
                "district": "Ranga Reddy",
                "market": "Gudimalkapur",
                "commodity": "Tomato",
                "variety": "Hybrid",
                "grade": "FAQ",
                "arrival_date": "28/12/2026",
                "min_price": "1400",
                "max_price": "2600",
                "modal_price": "2100",
            },
            {
                "state": "Telangana",
                "district": "Warangal",
                "market": "Warangal",
                "commodity": "Tomato",
                "variety": "Local",
                "grade": "FAQ",
                "arrival_date": "28/12/2026",
                "min_price": "0",
                "max_price": "1900",
                "modal_price": "1500",
            },
        ],
    }


def test_api_key_missing_returns_honest_empty_response(monkeypatch) -> None:
    mps.clear_market_cache()
    monkeypatch.setattr(mps.default_settings, "DATA_GOV_API_KEY", "")
    monkeypatch.setattr(mps.default_settings, "DATA_GOV_IN_API_KEY", "")

    resp = client.get("/api/v1/market-prices?state=Telangana&commodity=Tomato")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["status"] == "api_key_missing"
    assert data["records"] == []
    assert data["total_records"] == 0
    assert data["is_cached"] is False

    filt = client.get("/api/v1/market-prices/filters").json()["data"]
    assert filt["api_configured"] is False
    assert filt["default_state"] == "Telangana"
    assert filt["default_commodity"] == "Tomato"


def test_parse_float_distinguishes_zero_from_missing() -> None:
    assert mps._parse_float(0) == 0.0
    assert mps._parse_float("0") == 0.0
    assert mps._parse_float(None) is None
    assert mps._parse_float("") is None
    assert mps._parse_float("NA") is None
    assert mps._to_api_date_format("2026-12-28") == "28/12/2026"


def test_paginated_fetch_collects_all_batches_and_applies_date_filter() -> None:
    mps.clear_market_cache()
    cfg = Settings(
        DATA_GOV_API_KEY="TEST_SECRET_KEY_VALUE_DO_NOT_LEAK",
        MARKET_PRICES_CACHE_TTL_SECONDS=300,
    )
    offsets_seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params.get("api-key") == "TEST_SECRET_KEY_VALUE_DO_NOT_LEAK"
        assert request.url.params.get("filters[state]") == "Telangana"
        assert request.url.params.get("filters[commodity]") == "Tomato"
        assert request.url.params.get("filters[arrival_date]") == "28/12/2026"
        off = int(request.url.params.get("offset", "0"))
        offsets_seen.append(off)
        all_recs = _mock_records_single_day()["records"]
        # Simulate data.gov.in returning 2 rows per call even when limit=100.
        batch = all_recs[off : off + 2]
        return httpx.Response(
            200,
            json={"total": len(all_recs), "updated_date": "2026-12-28T16:01:08Z", "records": batch},
        )

    transport = httpx.MockTransport(handler)
    data = asyncio.run(
        mps.fetch_market_prices(
            state="Telangana",
            commodity="Tomato",
            arrival_date="2026-12-28",
            sort_by="modal_price",
            sort_order="desc",
            page=1,
            page_size=2,
            cfg=cfg,
            transport=transport,
        )
    )
    assert offsets_seen == [0, 2]
    assert data.status == "ok"
    assert data.is_cached is False
    assert data.source_updated_date == "2026-12-28T16:01:08Z"
    assert data.total_records == 3
    assert len(data.records) == 2
    assert data.records[0].market == "Gudimalkapur"
    assert data.records[1].market == "Bowenpally"
    # Genuine 0.0 is preserved!
    assert data.summary.min_price == 0.0
    assert data.summary.max_price == 2600.0
    assert data.summary.modal_price == 1800.0
    assert data.summary.latest_arrival_date == "28/12/2026"
    assert "TEST_SECRET_KEY_VALUE_DO_NOT_LEAK" not in json.dumps(data.model_dump())

    # Compare endpoint reuses cache cleanly.
    cmp_data = asyncio.run(
        mps.compare_markets(
            state="Telangana",
            commodity="Tomato",
            arrival_date="2026-12-28",
            markets=["Warangal", "Gudimalkapur"],
            cfg=cfg,
            transport=transport,
        )
    )
    assert len(cmp_data.items) == 2
    assert cmp_data.items[0].market == "Gudimalkapur"
    assert cmp_data.items[1].market == "Warangal"


def test_invalid_api_key_and_rate_limit_handled_safely() -> None:
    mps.clear_market_cache()
    secret = "BAD_SECRET_KEY_VALUE"
    cfg = Settings(DATA_GOV_API_KEY=secret, MARKET_PRICES_CACHE_TTL_SECONDS=60)

    res_403 = asyncio.run(
        mps.fetch_market_prices(
            state="Telangana",
            commodity="Tomato",
            cfg=cfg,
            transport=httpx.MockTransport(lambda _r: httpx.Response(403, text="Forbidden")),
        )
    )
    assert res_403.status == "invalid_api_key"
    assert secret not in json.dumps(res_403.model_dump())

    res_429 = asyncio.run(
        mps.fetch_market_prices(
            state="Telangana",
            commodity="Onion",
            cfg=cfg,
            transport=httpx.MockTransport(lambda _r: httpx.Response(429, text="Too many requests")),
        )
    )
    assert res_429.status == "rate_limited"
    assert secret not in json.dumps(res_429.model_dump())


def test_upstream_failure_falls_back_to_stale_cache_without_leaking_key() -> None:
    mps.clear_market_cache()
    secret = "SUPER_SECRET_DATA_GOV_KEY_XYZ"
    cfg_ok = Settings(DATA_GOV_API_KEY=secret, MARKET_PRICES_CACHE_TTL_SECONDS=60)

    first = asyncio.run(
        mps.fetch_market_prices(
            state="Telangana",
            commodity="Tomato",
            cfg=cfg_ok,
            transport=httpx.MockTransport(lambda _r: httpx.Response(200, json=_mock_records_single_day())),
        )
    )
    assert first.status == "ok"

    for entry in mps._MARKET_CACHE.values():
        entry.stored_monotonic -= 9999.0

    fallback = asyncio.run(
        mps.fetch_market_prices(
            state="Telangana",
            commodity="Tomato",
            cfg=cfg_ok,
            transport=httpx.MockTransport(lambda _r: httpx.Response(503, text="Upstream down")),
        )
    )
    assert fallback.status == "cached_fallback"
    assert fallback.is_cached is True
    assert fallback.total_records == 3
    assert secret not in json.dumps(fallback.model_dump())


def test_upstream_failure_without_cache_returns_source_unavailable() -> None:
    mps.clear_market_cache()
    secret = "ANOTHER_SECRET_KEY_123"
    cfg = Settings(DATA_GOV_API_KEY=secret, MARKET_PRICES_CACHE_TTL_SECONDS=60)

    def fail_handler(_req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused")

    res = asyncio.run(
        mps.fetch_market_prices(
            state="Andhra Pradesh",
            commodity="Onion",
            cfg=cfg,
            transport=httpx.MockTransport(fail_handler),
        )
    )
    assert res.status == "source_unavailable"
    assert res.records == []
    assert secret not in json.dumps(res.model_dump())
