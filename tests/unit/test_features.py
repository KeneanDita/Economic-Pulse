import numpy as np
import pandas as pd
import pytest

from economic_pulse.preprocessing.features import (
    FeatureConfig,
    add_pct_change,
    add_rolling,
    build_features,
    make_supervised,
)


def _panel(n=48, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2015-01-01", periods=n, freq="MS")
    return pd.DataFrame({"a": 100 + rng.normal(0, 1, n).cumsum(), "b": rng.normal(0, 1, n)}, index=idx)


CONFIG = FeatureConfig(columns=("a", "b"))


def test_features_at_t_do_not_change_when_the_future_changes():
    """Core leakage guarantee: rewriting all data after t leaves row t untouched."""
    panel = _panel()
    cut = panel.index[30]
    altered = panel.copy()
    altered.loc[altered.index > cut] = 1e6

    before = build_features(panel, CONFIG).loc[:cut]
    after = build_features(altered, CONFIG).loc[:cut]
    pd.testing.assert_frame_equal(before, after)


def test_feature_generation_is_deterministic():
    pd.testing.assert_frame_equal(build_features(_panel(), CONFIG), build_features(_panel(), CONFIG))


def test_rolling_is_trailing_and_requires_full_window():
    df = pd.DataFrame({"x": [1.0, 2.0, 3.0, 4.0]}, index=pd.date_range("2020-01-01", periods=4, freq="MS"))
    out = add_rolling(df, ["x"], [3], ["mean"])
    assert np.isnan(out.iloc[1, 0])
    assert out["x__roll3_mean"].iloc[2] == 2.0  # mean of rows 0..2, not 1..3


def test_pct_change_does_not_bridge_gaps():
    df = pd.DataFrame({"x": [100.0, np.nan, 120.0]}, index=pd.date_range("2020-01-01", periods=3, freq="MS"))
    out = add_pct_change(df, ["x"], [1])
    assert np.isnan(out["x__pct1"].iloc[2])


def test_supervised_target_is_horizon_months_ahead():
    feats = build_features(_panel(24), FeatureConfig(columns=("a",), lags=(), rolling_windows=()))
    target = pd.Series(np.arange(24.0), index=feats.index, name="y")
    X, y = make_supervised(feats, target, horizon=3)
    assert len(X) == 21
    assert y.loc[feats.index[0]] == 3.0
    assert (X.index == y.index).all()
    assert y.name == "y__h3"


def test_inference_row_is_available_from_build_features():
    panel = _panel()
    feats = build_features(panel, CONFIG)
    target = pd.Series(1.0, index=panel.index[:-6])
    X, _ = make_supervised(feats, target, horizon=1)
    assert feats.index[-1] not in X.index  # future unknown: excluded from training
    assert feats.index[-1] == panel.index[-1]  # but still produced for inference


def test_bad_inputs_raise():
    with pytest.raises(KeyError):
        build_features(_panel(), FeatureConfig(columns=("missing",)))
    with pytest.raises(ValueError):
        make_supervised(build_features(_panel(), CONFIG), pd.Series(dtype=float), horizon=0)
