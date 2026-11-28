from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

from economic_pulse.config import Settings
from economic_pulse.ingestion.http import FetchError, RawResponse, redact


class FakeClient:
    """Stands in for HttpClient. ``handler(url, params)`` returns a JSON-able body,
    bytes, or raises FetchError."""

    def __init__(self, handler: Callable[[str, dict], Any]) -> None:
        self.handler = handler
        self.calls: list[tuple[str, dict]] = []

    def get(self, url, params=None, headers=None, min_interval=None) -> RawResponse:
        params = params or {}
        self.calls.append((url, params))
        body = self.handler(url, params)
        content = body if isinstance(body, bytes) else json.dumps(body).encode()
        return RawResponse(url=url, params=redact(params), status=200, content=content)


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        project_root=tmp_path,
        data_dir=tmp_path / "data",
        reports_dir=tmp_path / "reports",
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        fred_api_key="test-key",
    )


@pytest.fixture
def seeded_settings(settings) -> Settings:
    """Settings whose tidy store holds a synthetic monthly CPI (with one spike), an annual
    World Bank series, and two news articles: enough to exercise every API endpoint."""
    from economic_pulse.ingestion import catalog
    from economic_pulse.ingestion.store import TidyStore

    tidy = TidyStore(settings.interim_dir)
    idx = pd.date_range("2001-01-01", "2024-06-01", freq="MS")
    rng = np.random.default_rng(1)
    cpi = 100 * np.exp(np.cumsum(0.01 + rng.normal(0, 0.005, len(idx))))
    cpi[90] *= 1.25  # one spike, so an anomaly exists
    slug = catalog.target().slug
    tidy.merge_observations("imf", slug, pd.DataFrame({"series": slug, "date": idx, "value": cpi}))
    years = pd.date_range("2000-01-01", "2023-01-01", freq="YS")
    tidy.merge_observations(
        "world_bank",
        "et_gdp_growth_pct",
        pd.DataFrame({"series": "et_gdp_growth_pct", "date": years, "value": 8.0}),
    )
    tidy.merge_news(
        pd.DataFrame(
            {
                "url": ["https://a", "https://b"],
                "title": ["A", "B"],
                "published_at": pd.to_datetime(["2024-01-03", "2024-02-05"], utc=True),
                "domain": "x",
                "language": "English",
                "source_country": "Ethiopia",
                "query_label": "eth_inflation",
            }
        )
    )
    return settings


@pytest.fixture
def fake_client_factory():
    return FakeClient


def wb_payload(values: dict[int, float | None], pages: int = 1) -> list:
    return [
        {"page": 1, "pages": pages, "per_page": 1000, "total": len(values), "lastupdated": "2026-10-01"},
        [
            {"date": str(y), "value": v, "countryiso3code": "ETH", "indicator": {"value": "x"}}
            for y, v in sorted(values.items(), reverse=True)
        ],
    ]


def fred_payload(values: dict[str, str]) -> dict:
    return {"observations": [{"date": d, "value": v} for d, v in values.items()]}


def imf_payload(values: dict[str, float | None]) -> dict:
    """Minimal SDMX-JSON 2.0 body as returned by api.imf.org (time axis padded with nulls)."""
    periods = sorted(values)
    return {
        "meta": {},
        "data": {
            "dataSets": [
                {
                    "series": {
                        "0:0:0:0:0": {
                            "observations": {str(i): [values[p], None, 0] for i, p in enumerate(periods)}
                        }
                    }
                }
            ],
            "structures": [
                {
                    "dimensions": {
                        "observation": [{"id": "TIME_PERIOD", "values": [{"value": p} for p in periods]}]
                    }
                }
            ],
        },
    }


__all__ = ["FakeClient", "FetchError", "fred_payload", "imf_payload", "wb_payload"]
