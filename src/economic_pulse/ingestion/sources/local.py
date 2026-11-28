"""Ingestion of locally supplied files (sources without an API, e.g. National Bank of Ethiopia).

Each local series has a reader registered in ``READERS`` keyed by series slug. The file is
archived verbatim as the raw snapshot, then parsed into tidy observations.
"""

from __future__ import annotations

import io
from collections.abc import Callable
from pathlib import Path

import pandas as pd

from economic_pulse.ingestion.catalog import SeriesSpec
from economic_pulse.ingestion.http import FetchError, RawResponse

LOCAL_FILES: dict[str, str] = {
    "et_nbe_usd_rate": "nbe/nbe_exchange_rates.csv",
}


def path_for(spec: SeriesSpec, external_dir: Path) -> Path:
    return external_dir / LOCAL_FILES[spec.slug]


def fetch(spec: SeriesSpec, external_dir: Path) -> list[RawResponse]:
    path = path_for(spec, external_dir)
    if not path.is_file():
        raise FileNotFoundError(path)
    return [RawResponse(url=path.as_uri(), params={}, status=200, content=path.read_bytes())]


def _read_nbe_rates(spec: SeriesSpec, content: bytes) -> pd.DataFrame:
    df = pd.read_csv(io.BytesIO(content))
    required = {"date", "usd_buy", "usd_sell"}
    if not required <= set(df.columns):
        raise FetchError(f"{spec.slug}: expected columns {sorted(required)}, got {list(df.columns)}")
    mid = (pd.to_numeric(df["usd_buy"], errors="coerce") + pd.to_numeric(df["usd_sell"], errors="coerce")) / 2
    return pd.DataFrame({"series": spec.slug, "date": df["date"], "value": mid})


READERS: dict[str, Callable[[SeriesSpec, bytes], pd.DataFrame]] = {
    "et_nbe_usd_rate": _read_nbe_rates,
}


def parse(spec: SeriesSpec, responses: list[RawResponse]) -> pd.DataFrame:
    frames = [READERS[spec.slug](spec, r.content) for r in responses]
    return (
        pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=["series", "date", "value"])
    )
