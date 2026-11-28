"""GDELT 2.0 DOC API client for news article metadata (no key required).

The API returns at most 250 articles per call and asks clients to send no more than one
request every five seconds, so history is collected in windows and long backfills are slow.
Coverage starts in 2017 for the DOC API's article list.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pandas as pd

from economic_pulse.ingestion.http import FetchError, HttpClient, RawResponse

BASE_URL = "https://api.gdeltproject.org/api/v2/doc/doc"
MIN_INTERVAL_SECONDS = 5.0
WINDOW_DAYS = 30

QUERIES: dict[str, str] = {
    "eth_inflation": '"Ethiopia" inflation',
    "eth_economy": '"Ethiopia" economy',
    "eth_food_prices": '"Ethiopia" "food prices"',
    "eth_exchange_rate": '"Ethiopia" birr',
    "eth_central_bank": '"National Bank of Ethiopia"',
    "eth_trade": '"Ethiopia" exports',
}


def windows(start: datetime, end: datetime, days: int = WINDOW_DAYS) -> list[tuple[datetime, datetime]]:
    out = []
    cur = start
    while cur < end:
        nxt = min(cur + timedelta(days=days), end)
        out.append((cur, nxt))
        cur = nxt
    return out


def fetch(client: HttpClient, label: str, start: datetime, end: datetime | None = None) -> list[RawResponse]:
    end = end or datetime.now(UTC)
    responses = []
    for w_start, w_end in windows(start, end):
        params = {
            "query": QUERIES[label],
            "mode": "ArtList",
            "format": "json",
            "maxrecords": 250,
            "sort": "DateAsc",
            "startdatetime": w_start.strftime("%Y%m%d%H%M%S"),
            "enddatetime": w_end.strftime("%Y%m%d%H%M%S"),
        }
        resp = client.get(BASE_URL, params=params, min_interval=MIN_INTERVAL_SECONDS)
        # GDELT answers some errors with HTTP 200 and a plain-text message.
        if resp.content.strip() and not resp.content.lstrip().startswith(b"{"):
            raise FetchError(f"GDELT error for {label}: {resp.content[:200]!r}")
        responses.append(resp)
    return responses


def parse(label: str, responses: list[RawResponse]) -> pd.DataFrame:
    rows = []
    for resp in responses:
        if not resp.content.strip():
            continue  # empty window
        for art in resp.json().get("articles") or []:
            rows.append(
                {
                    "url": art.get("url"),
                    "title": art.get("title"),
                    "published_at": pd.to_datetime(
                        art.get("seendate"), format="%Y%m%dT%H%M%SZ", utc=True, errors="coerce"
                    ),
                    "domain": art.get("domain"),
                    "language": art.get("language"),
                    "source_country": art.get("sourcecountry"),
                    "query_label": label,
                }
            )
    return pd.DataFrame(rows)
