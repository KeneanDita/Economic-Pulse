"""FRED observations API client. Requires ``FRED_API_KEY``."""

from __future__ import annotations

from datetime import date

import pandas as pd

from economic_pulse.ingestion.catalog import SeriesSpec
from economic_pulse.ingestion.http import FetchError, HttpClient, RawResponse

BASE_URL = "https://api.stlouisfed.org/fred/series/observations"


def fetch(spec: SeriesSpec, client: HttpClient, api_key: str, since: date | None = None) -> list[RawResponse]:
    params = {
        "series_id": spec.code,
        "api_key": api_key,
        "file_type": "json",
        "observation_start": (since or date(1960, 1, 1)).isoformat(),
        "frequency": "m",
        "aggregation_method": "avg",
    }
    resp = client.get(BASE_URL, params=params, min_interval=0.2)
    body = resp.json()
    if "observations" not in body:
        raise FetchError(f"FRED error for {spec.code}: {body.get('error_message', 'no observations')}")
    return [resp]


def parse(spec: SeriesSpec, responses: list[RawResponse]) -> pd.DataFrame:
    rows = [
        # FRED uses "." for missing or not-yet-released values.
        {"series": spec.slug, "date": obs["date"], "value": None if obs["value"] == "." else obs["value"]}
        for resp in responses
        for obs in resp.json()["observations"]
    ]
    return pd.DataFrame(rows, columns=["series", "date", "value"])
