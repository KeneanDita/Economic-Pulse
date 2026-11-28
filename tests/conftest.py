from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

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
