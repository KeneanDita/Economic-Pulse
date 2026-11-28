"""World Bank Indicators API v2 client."""

from __future__ import annotations

from datetime import date

import pandas as pd

from economic_pulse.ingestion.catalog import SeriesSpec
from economic_pulse.ingestion.http import FetchError, HttpClient, RawResponse

BASE_URL = "https://api.worldbank.org/v2"
PER_PAGE = 1000


def fetch(
    spec: SeriesSpec, client: HttpClient, start_year: int = 1960, end_year: int | None = None
) -> list[RawResponse]:
    """Fetch every page for one indicator. Annual data is small, so it is always fetched in full."""
    end_year = end_year or date.today().year
    url = f"{BASE_URL}/country/{spec.country}/indicator/{spec.code}"
    responses: list[RawResponse] = []
    page, pages = 1, 1
    while page <= pages:
        params = {"format": "json", "per_page": PER_PAGE, "date": f"{start_year}:{end_year}", "page": page}
        resp = client.get(url, params=params, min_interval=0.3)
        body = resp.json()
        if not isinstance(body, list) or not body or not isinstance(body[0], dict):
            raise FetchError(f"Unexpected World Bank payload for {spec.slug}: {str(body)[:200]}")
        if "message" in body[0]:  # API-level error, e.g. invalid indicator
            raise FetchError(f"World Bank error for {spec.slug}: {body[0]['message']}")
        responses.append(resp)
        pages = int(body[0].get("pages") or 1)
        page += 1
    return responses


def parse(spec: SeriesSpec, responses: list[RawResponse]) -> pd.DataFrame:
    rows = []
    for resp in responses:
        body = resp.json()
        for rec in body[1] if len(body) > 1 and body[1] else []:
            value = rec.get("value")
            rows.append(
                {
                    "series": spec.slug,
                    "date": pd.Timestamp(year=int(rec["date"]), month=1, day=1),
                    "value": float("nan") if value in (None, "") else value,
                }
            )
    return pd.DataFrame(rows, columns=["series", "date", "value"])


def last_updated(responses: list[RawResponse]) -> str | None:
    """The source's own last-updated date, recorded to track revisions."""
    for resp in responses:
        body = resp.json()
        if body and isinstance(body[0], dict) and body[0].get("lastupdated"):
            return str(body[0]["lastupdated"])
    return None
