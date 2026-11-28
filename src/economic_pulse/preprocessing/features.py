"""Feature engineering on an availability-aligned monthly panel.

Every feature at row ``t`` is computed only from panel rows ``<= t``. Because the panel is
indexed by availability (see :mod:`economic_pulse.preprocessing.cleaning`), that means only
information published by ``t`` is used. The same :func:`build_features` call serves both
training and inference: for inference, use the last row, whose target is still unknown.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class FeatureConfig:
    """Declarative feature recipe. Store it with a model to make features reproducible."""

    columns: tuple[str, ...]
    lags: tuple[int, ...] = (1, 3, 6, 12)
    rolling_windows: tuple[int, ...] = (3, 12)
    rolling_stats: tuple[str, ...] = ("mean", "std")
    pct_change_periods: tuple[int, ...] = (1, 12)
    include_levels: bool = True
    date_features: bool = True
    extra: dict = field(default_factory=dict)


def add_lags(df: pd.DataFrame, columns, lags) -> pd.DataFrame:
    return pd.DataFrame({f"{c}__lag{k}": df[c].shift(k) for c in columns for k in lags}, index=df.index)


def add_rolling(df: pd.DataFrame, columns, windows, stats=("mean", "std")) -> pd.DataFrame:
    """Trailing windows ending at ``t`` (inclusive): no centred or forward-looking windows."""
    out = {}
    for c in columns:
        for w in windows:
            roll = df[c].rolling(window=w, min_periods=w)
            for stat in stats:
                out[f"{c}__roll{w}_{stat}"] = getattr(roll, stat)()
    return pd.DataFrame(out, index=df.index)


def add_pct_change(df: pd.DataFrame, columns, periods) -> pd.DataFrame:
    out = {}
    for c in columns:
        for p in periods:
            prev = df[c].shift(p)
            # Gaps stay gaps (pandas would otherwise fill them before differencing).
            out[f"{c}__pct{p}"] = (df[c] / prev - 1) * 100
    return pd.DataFrame(out, index=df.index)


def add_date_features(index: pd.DatetimeIndex) -> pd.DataFrame:
    month = index.month
    return pd.DataFrame(
        {
            "month": month,
            "month_sin": np.sin(2 * np.pi * month / 12),
            "month_cos": np.cos(2 * np.pi * month / 12),
        },
        index=index,
    )


def build_features(panel: pd.DataFrame, config: FeatureConfig) -> pd.DataFrame:
    missing = set(config.columns) - set(panel.columns)
    if missing:
        raise KeyError(f"Panel is missing columns: {sorted(missing)}")
    cols = list(config.columns)
    parts = []
    if config.include_levels:
        parts.append(panel[cols])
    if config.lags:
        parts.append(add_lags(panel, cols, config.lags))
    if config.rolling_windows:
        parts.append(add_rolling(panel, cols, config.rolling_windows, config.rolling_stats))
    if config.pct_change_periods:
        parts.append(add_pct_change(panel, cols, config.pct_change_periods))
    if config.date_features:
        parts.append(add_date_features(panel.index))
    return pd.concat(parts, axis=1)


def make_supervised(
    features: pd.DataFrame, target: pd.Series, horizon: int
) -> tuple[pd.DataFrame, pd.Series]:
    """Pair features known at ``t`` with the target for period ``t + horizon``.

    Rows whose future target is not yet observed are dropped; keep them separately for
    inference by calling :func:`build_features` alone.
    """
    if horizon < 1:
        raise ValueError("horizon must be >= 1 month")
    target = target.asfreq("MS")
    y = target.reindex(features.index + pd.DateOffset(months=horizon))
    y.index = features.index
    y = y.rename(f"{target.name or 'target'}__h{horizon}")
    keep = y.notna()
    return features.loc[keep], y.loc[keep]
