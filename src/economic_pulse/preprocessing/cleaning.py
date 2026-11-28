"""Turn tidy observations into a leakage-safe monthly panel.

Two different time axes matter here:

* **Period**: the month an observation describes (CPI *for* June 2024).
* **Availability**: the month that value could first be known (published ~Sept 2024).

The forecasting target is indexed by period. Features are indexed by availability, so a
row dated ``t`` contains only values that were published by ``t``. Lower-frequency series
are carried forward from their release date until the next release. This represents "the
latest published value", not interpolation: no value is invented between observations.
"""

from __future__ import annotations

from collections.abc import Iterable

import pandas as pd

from economic_pulse.ingestion.catalog import SeriesSpec

# How long a release stays "the latest value" before the next one is due.
CARRY_FORWARD_MONTHS = {"annual": 11, "quarterly": 2, "monthly": 0, "daily": 0}


def series_frame(observations: pd.DataFrame, slug: str) -> pd.Series:
    """One series as a date-indexed float Series, missing values dropped."""
    s = observations.loc[observations["series"] == slug, ["date", "value"]].dropna()
    return s.set_index("date")["value"].sort_index().astype(float).rename(slug)


def to_monthly(series: pd.Series, frequency: str) -> pd.Series:
    """Put a series on a month-start index *by period*, without filling gaps.

    Daily values are averaged within each month. Annual and quarterly values stay at their
    period's first month; they are not spread across the other months.
    """
    if series.empty:
        return series
    if frequency == "daily":
        return series.resample("MS").mean()
    if frequency == "monthly":
        return series.asfreq("MS")
    return series  # annual/quarterly: already at period start; spacing handled at alignment


def align_to_availability(monthly: pd.Series, spec: SeriesSpec) -> pd.Series:
    """Re-index a period-indexed monthly series by the month each value became available."""
    if monthly.empty:
        return monthly
    shifted = monthly.copy()
    shifted.index = shifted.index + pd.DateOffset(months=spec.publication_lag_months)
    grid = pd.date_range(shifted.index.min(), shifted.index.max(), freq="MS")
    out = shifted.reindex(grid)
    limit = CARRY_FORWARD_MONTHS[spec.frequency]
    if limit:
        out = out.ffill(limit=limit)
    return out.rename(spec.slug)


def build_monthly_panel(
    observations: pd.DataFrame,
    specs: Iterable[SeriesSpec],
    start: str | pd.Timestamp | None = None,
    end: str | pd.Timestamp | None = None,
) -> pd.DataFrame:
    """Availability-aligned monthly panel: one column per series, one row per month."""
    columns = []
    for spec in specs:
        raw = series_frame(observations, spec.slug)
        if raw.empty:
            continue
        columns.append(align_to_availability(to_monthly(raw, spec.frequency), spec))
    if not columns:
        return pd.DataFrame()
    panel = pd.concat(columns, axis=1).sort_index()
    panel = panel.asfreq("MS")
    if start is not None or end is not None:
        panel = panel.loc[start:end]
    panel.index.name = "date"
    return panel


def yoy_inflation(cpi: pd.Series) -> pd.Series:
    """Year-over-year inflation in percent from a monthly price index (period-indexed)."""
    cpi = cpi.asfreq("MS")
    return ((cpi / cpi.shift(12) - 1) * 100).rename("inflation_yoy")


def mom_inflation(cpi: pd.Series) -> pd.Series:
    """Month-over-month inflation in percent."""
    cpi = cpi.asfreq("MS")
    return ((cpi / cpi.shift(1) - 1) * 100).rename("inflation_mom")


def build_target(observations: pd.DataFrame, spec: SeriesSpec) -> pd.Series:
    """The forecasting target (YoY inflation), indexed by period, not by availability."""
    return yoy_inflation(series_frame(observations, spec.slug)).dropna()
