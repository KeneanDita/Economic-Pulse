"""Run and persist the baseline evaluation (Issue #8)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from economic_pulse.evaluation import splits
from economic_pulse.evaluation.backtest import HORIZONS, rolling_origin_forecasts, score
from economic_pulse.ingestion import catalog
from economic_pulse.models.forecasting.baselines import BASELINES
from economic_pulse.preprocessing.cleaning import build_target


def run_baseline_evaluation(observations: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Backtest every baseline on the validation window. Returns (forecasts, scores, metadata)."""
    spec = catalog.target()
    y = build_target(observations, spec)
    lag = spec.publication_lag_months
    forecasts = rolling_origin_forecasts(
        y,
        BASELINES,
        HORIZONS,
        start=splits.VALIDATION_START,
        end=splits.VALIDATION_END,
        publication_lag=lag,
    )
    # Forecasts are kept only if the *target period* is inside validation: the test set
    # stays untouched.
    forecasts = forecasts[forecasts["period"] <= splits.VALIDATION_END].reset_index(drop=True)
    scores = score(forecasts, splits.train(y), lag)
    meta = {
        "generated_at": datetime.now(UTC).isoformat(),
        "target": spec.slug,
        "target_transform": "yoy_pct",
        "publication_lag_months": lag,
        "horizons": list(HORIZONS),
        "evaluation_window": [f"{splits.VALIDATION_START:%Y-%m}", f"{splits.VALIDATION_END:%Y-%m}"],
        "mase_scale": "in-sample naive MAE on the training window at step horizon + publication lag",
        "target_last_period": f"{y.index.max():%Y-%m}",
    }
    return forecasts, scores, meta


def write_baseline_report(observations: pd.DataFrame, out_dir: Path) -> list[Path]:
    forecasts, scores, meta = run_baseline_evaluation(observations)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = [
        out_dir / "baseline_forecasts.csv",
        out_dir / "baseline_scores.csv",
        out_dir / "baseline_meta.json",
    ]
    forecasts.to_csv(paths[0], index=False, date_format="%Y-%m-%d")
    scores.to_csv(paths[1], index=False, float_format="%.4f")
    paths[2].write_text(json.dumps(meta, indent=2))
    return paths
