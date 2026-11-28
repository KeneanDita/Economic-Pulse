import numpy as np
import pandas as pd
import pytest

from economic_pulse.evaluation.backtest import rolling_origin_forecasts, score
from economic_pulse.evaluation.metrics import mae, mase, mase_scale, rmse
from economic_pulse.models.forecasting.baselines import (
    empirical_interval,
    forecast,
    history_at,
    latest_origin,
)

LAG = 3


def _y(n=60, start="2015-01-01"):
    idx = pd.date_range(start, periods=n, freq="MS")
    return pd.Series(np.arange(n, dtype=float), index=idx, name="y")


def test_history_respects_publication_lag():
    y = _y()
    hist = history_at(y, pd.Timestamp("2018-06-01"), LAG)
    assert hist.index.max() == pd.Timestamp("2018-03-01")


@pytest.mark.parametrize("model", ["naive", "seasonal_naive", "historical_mean"])
def test_forecast_ignores_unpublished_data(model):
    """Leakage guarantee: changing data after origin - lag does not change the forecast."""
    y = _y()
    origin = pd.Timestamp("2018-06-01")
    altered = y.copy()
    altered.loc["2018-04-01":] = 1e6
    assert forecast(y, origin, 3, model, LAG) == forecast(altered, origin, 3, model, LAG)


def test_baseline_values():
    y = _y()
    origin = pd.Timestamp("2018-06-01")  # last known: 2018-03 (value 38)
    assert forecast(y, origin, 1, "naive", LAG) == (pd.Timestamp("2018-07-01"), 38.0)
    # Target period 2018-07; latest published July is 2017-07 (value 30).
    assert forecast(y, origin, 1, "seasonal_naive", LAG)[1] == 30.0
    assert forecast(y, origin, 1, "historical_mean", LAG)[1] == pytest.approx(np.mean(np.arange(39)))


def test_latest_origin_is_last_period_plus_lag():
    assert latest_origin(_y(), LAG) == pd.Timestamp("2019-12-01") + pd.DateOffset(months=3)


def test_empirical_interval_brackets_point_and_needs_enough_errors():
    errors = pd.Series(np.linspace(-2, 2, 101))
    iv = empirical_interval(errors, 10.0)
    assert iv["lower_95"] < iv["lower_80"] < 10.0 < iv["upper_80"] < iv["upper_95"]
    assert empirical_interval(errors.iloc[:5], 10.0) == {}


def test_rolling_origin_is_chronological_and_complete():
    y = _y()
    fc = rolling_origin_forecasts(y, ["naive"], [1, 6], "2018-01-01", "2018-12-01", LAG)
    by_h = fc.groupby("horizon")
    assert by_h.size().to_dict() == {1: 11, 6: 6}
    for _, g in by_h:
        assert g["origin"].is_monotonic_increasing
    assert (fc["period"] <= pd.Timestamp("2018-12-01")).all()
    # Naive on a +1/month trend is always (h + lag) too low.
    assert (fc.loc[fc["horizon"] == 1, "error"] == 4.0).all()


def test_metrics():
    a, p = pd.Series([1.0, 2.0, 3.0]), pd.Series([1.0, 1.0, 5.0])
    assert mae(a, p) == 1.0
    assert rmse(a, p) == pytest.approx(np.sqrt(5 / 3))
    assert mase_scale(_y(), step=1) == 1.0
    assert mase(a, p, 2.0) == 0.5
    assert np.isnan(mase(a, p, 0.0))


def test_score_table_columns():
    y = _y()
    fc = rolling_origin_forecasts(y, ["naive", "historical_mean"], [1], "2018-01-01", None, LAG)
    sc = score(fc, y.loc[:"2017-12-01"], LAG)
    assert set(sc.columns) == {"model", "horizon", "n_forecasts", "MAE", "RMSE", "MASE"}
    assert sc.iloc[0]["model"] == "naive"  # ranked by MAE: naive wins on a smooth trend
