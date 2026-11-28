"""IMF SDMX 3.0 data API client (api.imf.org).

The legacy ``dataservices.imf.org`` SDMX 2.1 service used by the first ingestion script has
been retired; this targets its replacement. Series codes in the catalog are written as
``<agency>/<dataflow>/<key>``, e.g. ``IMF.STA/CPI/ETH.CPI._T.IX.M``.
"""

from __future__ import annotations

import re
from datetime import date

import pandas as pd

from economic_pulse.ingestion.catalog import SeriesSpec
from economic_pulse.ingestion.http import FetchError, HttpClient, RawResponse

BASE_URL = "https://api.imf.org/external/sdmx/3.0/data/dataflow"

_PERIOD = re.compile(r"^(\d{4})(?:-?([MQ])(\d{1,2}))?$")


def _split_code(code: str) -> tuple[str, str, str]:
    agency, dataflow, key = code.split("/", 2)
    return agency, dataflow, key


def fetch(spec: SeriesSpec, client: HttpClient, since: date | None = None) -> list[RawResponse]:
    agency, dataflow, key = _split_code(spec.code)
    url = f"{BASE_URL}/{agency}/{dataflow}/+/{key}"
    params = {"startPeriod": (since or date(1990, 1, 1)).strftime("%Y-%m")}
    resp = client.get(url, params=params, headers={"Accept": "application/json"}, min_interval=0.5)
    body = resp.json()
    if not isinstance(body, dict) or "data" not in body:
        raise FetchError(f"Unexpected IMF payload for {spec.slug}: {str(body)[:200]}")
    return [resp]


def parse_period(period: str) -> pd.Timestamp:
    """'2016-M12' / '2016M12' -> 2016-12-01, '2016-Q2' -> 2016-04-01, '2016' -> 2016-01-01."""
    match = _PERIOD.match(period.strip())
    if not match:
        raise ValueError(f"Unrecognised SDMX period: {period!r}")
    year, kind, num = match.groups()
    month = 1 if kind is None else int(num) if kind == "M" else (int(num) - 1) * 3 + 1
    return pd.Timestamp(year=int(year), month=month, day=1)


def parse(spec: SeriesSpec, responses: list[RawResponse]) -> pd.DataFrame:
    rows = []
    for resp in responses:
        data = resp.json()["data"]
        datasets = data.get("dataSets") or []
        if not datasets:
            continue
        structure = data["structures"][0]
        obs_dims = structure["dimensions"]["observation"]
        time_idx = next(i for i, d in enumerate(obs_dims) if d["id"] == "TIME_PERIOD")
        periods = [v["value"] for v in obs_dims[time_idx]["values"]]

        for series in (datasets[0].get("series") or {}).values():
            for obs_key, obs in (series.get("observations") or {}).items():
                value = obs[0] if obs else None
                if value is None:
                    continue  # IMF pads the time axis with empty cells; these are not observations
                period = periods[int(obs_key.split(":")[time_idx])]
                rows.append({"series": spec.slug, "date": parse_period(period), "value": value})
    return pd.DataFrame(rows, columns=["series", "date", "value"])
