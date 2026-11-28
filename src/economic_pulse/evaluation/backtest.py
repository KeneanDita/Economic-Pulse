"""Rolling-origin (expanding-window) backtests.

For every origin in the evaluation window the model refits on data published by that origin
only and forecasts each horizon. No shuffling and no peeking: an origin's forecast never
depends on data published after it.
"""

from __future__ import annotations

from collections.abc import Iterable

import pandas as pd

from economic_pulse.evaluation.metrics import mae, mase, mase_scale, rmse
from economic_pulse.models.forecasting.baselines import BASELINES, forecast

HORIZONS = (1, 3, 6)


def rolling_origin_forecasts(
    y: pd.Series,
    models: Iterable[str],
    horizons: Iterable[int],
    start: str | pd.Timestamp,
    end: str | pd.Timestamp | None,
    publication_lag: int,
) -> pd.DataFrame:
    """One row per (model, horizon, origin) with forecast, actual, and error."""
    y = y.asfreq("MS")
    horizons = tuple(horizons)
    first_origin = pd.Timestamp(start)
    last_period = y.dropna().index.max() if end is None else pd.Timestamp(end)
    rows = []
    for model in models:
        if model not in BASELINES:
            raise KeyError(f"Unknown model {model!r}")
        for h in horizons:
            origin = first_origin
            while origin + pd.DateOffset(months=h) <= last_period:
                period, pred = forecast(y, origin, h, model, publication_lag)
                actual = y.get(period)
                if pd.notna(actual):
                    rows.append(
                        {
                            "model": model,
                            "horizon": h,
                            "origin": origin,
                            "period": period,
                            "forecast": pred,
                            "actual": float(actual),
                            "error": float(actual) - pred,
                        }
                    )
                origin += pd.DateOffset(months=1)
    return pd.DataFrame(rows)


def score(forecasts: pd.DataFrame, y_train: pd.Series, publication_lag: int) -> pd.DataFrame:
    """MAE, RMSE, and MASE per (model, horizon).

    MASE scales by the in-sample naive error at the *same effective step*
    (horizon + publication lag), so values are comparable across horizons.
    """
    rows = []
    for (model, h), g in forecasts.groupby(["model", "horizon"]):
        scale = mase_scale(y_train, step=h + publication_lag)
        rows.append(
            {
                "model": model,
                "horizon": h,
                "n_forecasts": len(g),
                "MAE": mae(g["actual"], g["forecast"]),
                "RMSE": rmse(g["actual"], g["forecast"]),
                "MASE": mase(g["actual"], g["forecast"], scale),
            }
        )
    return pd.DataFrame(rows).sort_values(["horizon", "MAE"]).reset_index(drop=True)
