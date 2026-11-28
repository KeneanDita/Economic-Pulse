"""Tidy formats shared by every source.

Observations are long-format: one row per (series, period). ``date`` is the *start* of the
period (e.g. 2020-01-01 for the year 2020 or for January 2020). Missing values the source
explicitly reports are kept as NaN so data quality checks can count them.
"""

from __future__ import annotations

import pandas as pd

OBSERVATION_COLUMNS = ["series", "date", "value"]
NEWS_COLUMNS = [
    "url",
    "title",
    "published_at",
    "domain",
    "language",
    "source_country",
    "query_label",
]


class SchemaError(ValueError):
    pass


def empty_observations() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "series": pd.Series(dtype="string"),
            "date": pd.Series(dtype="datetime64[ns]"),
            "value": pd.Series(dtype="float64"),
        }
    )


def normalize_observations(df: pd.DataFrame) -> pd.DataFrame:
    """Coerce to the observation schema, sort, and validate keys.

    Raises :class:`SchemaError` if any row has an unparseable date or if (series, date)
    is duplicated with conflicting values: a parser bug must never pass silently.
    """
    missing = set(OBSERVATION_COLUMNS) - set(df.columns)
    if missing:
        raise SchemaError(f"Observation frame missing columns: {sorted(missing)}")
    if df.empty:
        return empty_observations()

    out = df[OBSERVATION_COLUMNS].copy()
    out["series"] = out["series"].astype("string")
    out["date"] = pd.to_datetime(out["date"], errors="coerce").astype("datetime64[ns]")
    out["value"] = pd.to_numeric(out["value"], errors="coerce").astype("float64")

    if out["date"].isna().any():
        raise SchemaError(f"{int(out['date'].isna().sum())} observation(s) have invalid dates")

    out = out.drop_duplicates()
    dupes = out.duplicated(["series", "date"], keep=False)
    if dupes.any():
        sample = out.loc[dupes].head(3).to_dict("records")
        raise SchemaError(f"Conflicting duplicate observations, e.g. {sample}")

    return out.sort_values(["series", "date"]).reset_index(drop=True)


def normalize_news(df: pd.DataFrame) -> pd.DataFrame:
    for col in NEWS_COLUMNS:
        if col not in df.columns:
            df[col] = pd.NA
    out = df[NEWS_COLUMNS].copy()
    out["published_at"] = pd.to_datetime(out["published_at"], utc=True, errors="coerce")
    out = out.dropna(subset=["url", "published_at"])
    out = out.drop_duplicates(subset=["url"], keep="first")
    return out.sort_values("published_at").reset_index(drop=True)
