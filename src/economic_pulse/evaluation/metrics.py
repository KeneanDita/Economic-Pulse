"""Point-forecast error metrics."""

from __future__ import annotations

import numpy as np
import pandas as pd


def mae(actual: pd.Series, predicted: pd.Series) -> float:
    return float(np.mean(np.abs(actual - predicted)))


def rmse(actual: pd.Series, predicted: pd.Series) -> float:
    return float(np.sqrt(np.mean((actual - predicted) ** 2)))


def mase_scale(train: pd.Series, step: int = 1) -> float:
    """In-sample MAE of the ``step``-ahead naive forecast on the training data."""
    train = train.dropna()
    diffs = (train - train.shift(step)).dropna().abs()
    return float(diffs.mean()) if len(diffs) else float("nan")


def mase(actual: pd.Series, predicted: pd.Series, scale: float) -> float:
    """Mean absolute scaled error: below 1 beats the in-sample naive forecast."""
    if not np.isfinite(scale) or scale == 0:
        return float("nan")
    return mae(actual, predicted) / scale
