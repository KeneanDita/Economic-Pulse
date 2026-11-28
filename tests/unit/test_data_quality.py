from datetime import date

import numpy as np
import pandas as pd

from economic_pulse.analysis.data_quality import (
    QualityConfig,
    check_series,
    flag_observations,
    run_quality_checks,
)
from economic_pulse.analysis.reports import quality_report_markdown, target_coverage
from economic_pulse.ingestion import catalog

CFG = QualityConfig(today=date(2026, 11, 1))
MONTHLY = catalog.target()  # index unit, monthly
ANNUAL_PCT = catalog.get("et_cpi_inflation_pct")


def _monthly(n=24, start="2020-01-01", growth=0.01):
    dates = pd.date_range(start, periods=n, freq="MS")
    return pd.DataFrame({"date": dates, "value": 100 * (1 + growth) ** np.arange(n)})


def _checks(issues):
    return set(issues["check"])


def test_clean_series_has_no_errors():
    issues = check_series(_monthly(), MONTHLY, CFG)
    assert (issues["severity"] == "error").sum() == 0
    assert "suspicious_change" not in _checks(issues)


def test_missing_period_and_missing_value_are_counted():
    df = _monthly().drop(index=5)
    df.loc[10, "value"] = np.nan
    issues = check_series(df, MONTHLY, CFG)
    assert (issues["check"] == "missing_period").sum() == 1
    assert (issues["check"] == "missing_value").sum() == 1


def test_duplicates_misaligned_future_and_impossible_values():
    df = _monthly()
    df = pd.concat([df, df.iloc[[3]].assign(value=999.0)], ignore_index=True)
    df.loc[len(df)] = [pd.Timestamp("2021-06-15"), 120.0]
    df.loc[len(df)] = [pd.Timestamp("2030-01-01"), 130.0]
    df.loc[0, "value"] = -1.0
    checks = _checks(check_series(df, MONTHLY, CFG))
    assert {"duplicate", "misaligned_date", "future_date", "impossible_value"} <= checks


def test_spike_is_flagged_but_not_removed():
    df = _monthly(36)
    df.loc[20, "value"] *= 3
    issues = check_series(df, MONTHLY, CFG)
    spikes = issues[issues["check"] == "suspicious_change"]
    assert pd.Timestamp(df.loc[20, "date"]) in set(spikes["date"])

    obs = df.assign(series=MONTHLY.slug)
    flagged = flag_observations(obs, issues)
    assert len(flagged) == len(obs)
    assert flagged["value"].equals(obs["value"])
    assert "suspicious_change" in flagged.loc[20, "qc_flags"]


def test_frequency_mismatch_detected():
    df = pd.DataFrame({"date": pd.date_range("2000-01-01", periods=10, freq="YS"), "value": 5.0})
    assert "frequency" in _checks(check_series(df, MONTHLY, CFG))


def test_percent_inflation_can_be_negative_but_not_below_minus_100():
    df = pd.DataFrame(
        {"date": pd.date_range("2000-01-01", periods=5, freq="YS"), "value": [-2, 3, 5, -150, 4]}
    )
    issues = check_series(df, ANNUAL_PCT, CFG)
    bad = issues[issues["check"] == "impossible_value"]
    assert bad["value"].tolist() == [-150]


def test_results_are_reproducible():
    obs = _monthly(60).assign(series=MONTHLY.slug)
    a = run_quality_checks(obs, [MONTHLY], CFG)
    b = run_quality_checks(obs, [MONTHLY], CFG)
    pd.testing.assert_frame_equal(a[0], b[0])
    pd.testing.assert_frame_equal(a[1], b[1])


def test_target_coverage_and_report():
    obs = _monthly(15 * 12, start="2005-01-01").assign(series=MONTHLY.slug)
    cov = target_coverage(obs)
    assert cov["cpi_months"] == 180
    assert cov["yoy_months"] == 168
    assert cov["yoy_longest_run"] == 168
    md, summary, _ = quality_report_markdown(obs)
    assert "Verdict: sufficient" in md
    assert summary.loc[0, "n_obs"] == 180


def test_padding_outside_coverage_is_not_counted_as_missing():
    df = pd.DataFrame(
        {
            "date": pd.date_range("1960-01-01", periods=8, freq="YS"),
            "value": [None, None, 1, 2, None, 3, 4, None],
        }
    )
    issues = check_series(df, ANNUAL_PCT, CFG)
    missing = issues[issues["check"] == "missing_value"]
    assert missing["date"].tolist() == [pd.Timestamp("1964-01-01")]
