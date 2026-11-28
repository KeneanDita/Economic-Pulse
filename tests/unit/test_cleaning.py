import numpy as np
import pandas as pd
import pytest

from economic_pulse.ingestion import catalog
from economic_pulse.preprocessing.cleaning import (
    align_to_availability,
    build_monthly_panel,
    build_target,
    to_monthly,
    yoy_inflation,
)

CPI = catalog.target()  # monthly, 3-month publication lag
WB = catalog.get("et_gdp_growth_pct")  # annual, 18-month lag


def _obs(slug, dates, values):
    return pd.DataFrame({"series": slug, "date": pd.to_datetime(dates), "value": values})


def test_monthly_values_move_to_their_availability_month():
    s = pd.Series([100.0, 101.0], index=pd.to_datetime(["2020-01-01", "2020-02-01"]))
    out = align_to_availability(to_monthly(s, "monthly"), CPI)
    assert out.index[0] == pd.Timestamp("2020-04-01")  # Jan CPI known in April
    assert out.tolist() == [100.0, 101.0]


def test_monthly_gaps_are_not_filled():
    s = pd.Series([1.0, 3.0], index=pd.to_datetime(["2020-01-01", "2020-03-01"]))
    out = align_to_availability(to_monthly(s, "monthly"), CPI)
    assert np.isnan(out.loc["2020-05-01"])


def test_annual_value_is_a_step_from_release_not_an_interpolation():
    s = pd.Series([5.0, 7.0], index=pd.to_datetime(["2018-01-01", "2019-01-01"]))
    out = align_to_availability(s, WB)
    # 2018 value published July 2019, held until the 2019 value arrives July 2020.
    assert out.index[0] == pd.Timestamp("2019-07-01")
    assert set(out.loc["2019-07-01":"2020-06-01"]) == {5.0}
    assert out.loc["2020-07-01"] == 7.0
    assert len(set(out.dropna())) == 2  # no in-between values invented


def test_daily_is_averaged_per_month():
    s = pd.Series([1.0, 3.0, 10.0], index=pd.to_datetime(["2020-01-02", "2020-01-20", "2020-02-03"]))
    assert to_monthly(s, "daily").tolist() == [2.0, 10.0]


def test_panel_combines_frequencies_on_monthly_grid():
    obs = pd.concat(
        [
            _obs(CPI.slug, pd.date_range("2018-01-01", periods=36, freq="MS"), np.arange(36.0) + 100),
            _obs(WB.slug, ["2017-01-01", "2018-01-01"], [4.0, 6.0]),
        ]
    )
    panel = build_monthly_panel(obs, [CPI, WB])
    assert panel.index.freqstr == "MS"
    assert list(panel.columns) == [CPI.slug, WB.slug]
    assert panel.loc["2018-04-01", CPI.slug] == 100.0


def test_yoy_inflation_and_target():
    dates = pd.date_range("2019-01-01", periods=24, freq="MS")
    cpi = pd.Series(np.r_[np.full(12, 100.0), np.full(12, 110.0)], index=dates)
    assert yoy_inflation(cpi).dropna().round(6).unique().tolist() == [10.0]
    target = build_target(_obs(CPI.slug, dates, cpi.values), CPI)
    assert target.index[0] == pd.Timestamp("2020-01-01")  # indexed by period, not availability
    assert len(target) == 12


@pytest.mark.parametrize("slug", ["et_cpi_index_monthly", "et_gdp_growth_pct", "crude_oil_wti_usd"])
def test_every_series_has_a_publication_lag(slug):
    assert catalog.get(slug).publication_lag_months >= 1
