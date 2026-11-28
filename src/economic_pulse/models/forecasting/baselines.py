"""Baseline forecasters for the inflation target (Issue #8).

Conventions shared by every model in this project:

* The target ``y`` is indexed by **period** (YoY inflation *for* a month).
* A forecast is made at an **origin** month ``t``. Because CPI is published with a lag, the
  latest period known at ``t`` is ``t - publication_lag``. A forecast for horizon ``h`` is
  for period ``t + h``, so it lies ``h + publication_lag`` steps beyond the last observation.
* A model sees ``y`` only up to that last known period. :func:`history_at` enforces this.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd

Forecaster = Callable[[pd.Series, pd.Timestamp], float]


def history_at(y: pd.Series, origin: pd.Timestamp, publication_lag: int) -> pd.Series:
    """Target history that was actually published by ``origin``."""
    last_known = origin - pd.DateOffset(months=publication_lag)
    return y.loc[:last_known].dropna()


def naive(history: pd.Series, target_period: pd.Timestamp) -> float:
    """Last observed value."""
    return float(history.iloc[-1])


def seasonal_naive(history: pd.Series, target_period: pd.Timestamp, season: int = 12) -> float:
    """Most recent observed value from the same calendar month as ``target_period``."""
    same_month = history[history.index.month == target_period.month]
    return float(same_month.iloc[-1]) if len(same_month) else float(history.iloc[-1])


def historical_mean(history: pd.Series, target_period: pd.Timestamp) -> float:
    """Mean of all observed values (expanding window)."""
    return float(history.mean())


BASELINES: dict[str, Forecaster] = {
    "naive": naive,
    "seasonal_naive": seasonal_naive,
    "historical_mean": historical_mean,
}

DESCRIPTIONS = {
    "naive": "Last published value carried forward.",
    "seasonal_naive": "Last published value for the same calendar month.",
    "historical_mean": "Average of all published values so far.",
}


def forecast(
    y: pd.Series, origin: pd.Timestamp, horizon: int, model: str, publication_lag: int
) -> tuple[pd.Timestamp, float]:
    """Point forecast for period ``origin + horizon`` using only data published by ``origin``."""
    history = history_at(y, origin, publication_lag)
    if history.empty:
        raise ValueError(f"No published history at origin {origin:%Y-%m}")
    target_period = origin + pd.DateOffset(months=horizon)
    return target_period, BASELINES[model](history, target_period)


def latest_origin(y: pd.Series, publication_lag: int) -> pd.Timestamp:
    """The origin at which the newest observation became available: 'now', from the data."""
    return y.dropna().index.max() + pd.DateOffset(months=publication_lag)


def empirical_interval(errors: pd.Series, point: float, levels=(0.8, 0.95)) -> dict[str, float]:
    """Prediction interval from the quantiles of past forecast errors (actual - forecast).

    Makes no distributional assumption; it reflects how wrong this model has actually been at
    this horizon. Returns {} when there are too few past errors to say anything.
    """
    errors = errors.dropna()
    if len(errors) < 20:
        return {}
    out = {}
    for level in levels:
        lo, hi = np.quantile(errors, [(1 - level) / 2, 1 - (1 - level) / 2])
        pct = round(level * 100)
        out[f"lower_{pct}"] = float(point + lo)
        out[f"upper_{pct}"] = float(point + hi)
    return out
