"""Data quality validation for tidy observation series.

Every check *reports*; none modifies or drops data. Suspicious values are flagged so a
person can decide what they mean (a data error, or a real event such as a devaluation).

Checks
------
missing_value     the source reported a period with no value
missing_period    a period inside the series' span has no row at all
duplicate         more than one row for the same (series, date)
misaligned_date   date is not the start of its period (e.g. a monthly date not on day 1)
future_date       date is after today
impossible_value  violates the unit's physical bounds (e.g. a price <= 0)
suspicious_change period-over-period change is an extreme outlier (robust z-score)
frequency         observed spacing does not match the catalog frequency
stale             the latest observation is old relative to the series' frequency
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd

from economic_pulse.ingestion.catalog import SeriesSpec

FREQ_ALIAS = {"annual": "YS", "quarterly": "QS", "monthly": "MS", "daily": "D"}
PERIOD_ALIAS = {"annual": "Y", "quarterly": "Q", "monthly": "M", "daily": "D"}
FREQ_DAYS = {"annual": 365.25, "quarterly": 91.3, "monthly": 30.4, "daily": 1.0}
# How many periods may pass after the last observation before a series counts as stale.
# World Bank annual data routinely lags 1-2 years, so annual tolerance is generous.
STALE_PERIODS = {"annual": 3, "quarterly": 3, "monthly": 4, "daily": 30}

ISSUE_COLUMNS = ["series", "date", "check", "severity", "value", "detail"]


@dataclass(frozen=True)
class QualityConfig:
    suspicious_z: float = 6.0  # robust z threshold on period-over-period change
    min_points_for_outliers: int = 8
    today: date | None = None


def _issue(series, when, check, severity, value=np.nan, detail="") -> dict:
    return {
        "series": series,
        "date": when,
        "check": check,
        "severity": severity,
        "value": value,
        "detail": detail,
    }


def _changes(values: pd.Series, unit_kind: str) -> pd.Series:
    """Log-differences for strictly positive level series, plain differences otherwise."""
    if unit_kind in ("index", "price", "rate", "level") and (values > 0).all():
        return np.log(values).diff()
    return values.diff()


def robust_z(x: pd.Series) -> pd.Series:
    """Median/MAD z-score: resistant to the very outliers it is meant to find."""
    med = x.median()
    dev = (x - med).abs()
    mad = dev.median()
    if np.isfinite(mad) and mad > 1e-12:
        return 0.6745 * (x - med) / mad
    # More than half the changes are identical (e.g. a smooth or step series): MAD is zero,
    # so fall back to the mean absolute deviation, scaled to be comparable to a std. dev.
    meanad = dev.mean()
    if not np.isfinite(meanad) or meanad <= 1e-12:
        return pd.Series(0.0, index=x.index)
    return (x - med) / (1.2533 * meanad)


def check_series(df: pd.DataFrame, spec: SeriesSpec, config: QualityConfig | None = None) -> pd.DataFrame:
    """Run all checks on one series (columns: date, value). Returns an issue table."""
    config = config or QualityConfig()
    today = pd.Timestamp(config.today or date.today())
    slug = spec.slug
    issues: list[dict] = []

    dates = pd.to_datetime(df["date"], errors="coerce")
    bad_dates = dates.isna()
    for raw in df.loc[bad_dates, "date"]:
        issues.append(_issue(slug, pd.NaT, "invalid_date", "error", detail=f"unparseable date {raw!r}"))
    data = pd.DataFrame(
        {"date": dates[~bad_dates], "value": pd.to_numeric(df.loc[~bad_dates, "value"], errors="coerce")}
    )

    dup_mask = data.duplicated("date", keep=False)
    for when, grp in data[dup_mask].groupby("date"):
        issues.append(
            _issue(slug, when, "duplicate", "error", detail=f"{len(grp)} rows: {grp['value'].tolist()}")
        )
    data = data.drop_duplicates("date", keep="last").sort_values("date").reset_index(drop=True)

    # Sources such as the World Bank pad requests with empty years before a series starts or
    # after its latest release. Those are outside coverage, not gaps, so trim them.
    valid_pos = data.index[data["value"].notna()]
    if len(valid_pos):
        data = data.loc[valid_pos[0] : valid_pos[-1]]

    for row in data[data["value"].isna()].itertuples():
        issues.append(_issue(slug, row.date, "missing_value", "warning", detail="source reported no value"))

    freq = spec.frequency
    if freq in FREQ_ALIAS and len(data) >= 2:
        aligned = data["date"] == data["date"].dt.to_period(PERIOD_ALIAS[freq]).dt.start_time
        for row in data[~aligned].itertuples():
            issues.append(
                _issue(
                    slug,
                    row.date,
                    "misaligned_date",
                    "warning",
                    row.value,
                    f"not the start of a {freq} period",
                )
            )

        if freq != "daily":  # daily series legitimately skip weekends and holidays
            expected = pd.date_range(data["date"].min(), data["date"].max(), freq=FREQ_ALIAS[freq])
            for when in expected.difference(data["date"]):
                issues.append(
                    _issue(slug, when, "missing_period", "warning", detail="no row for this period")
                )

        spacing = data["date"].diff().dt.days.median()
        if spacing and abs(spacing - FREQ_DAYS[freq]) / FREQ_DAYS[freq] > 0.5 and freq != "daily":
            issues.append(
                _issue(
                    slug,
                    pd.NaT,
                    "frequency",
                    "error",
                    detail=f"median spacing {spacing:.0f} days, expected ~{FREQ_DAYS[freq]:.0f} ({freq})",
                )
            )

    for row in data[data["date"] > today].itertuples():
        issues.append(_issue(slug, row.date, "future_date", "error", row.value))

    values = data.dropna(subset=["value"])
    impossible = {
        "index": values["value"] <= 0,
        "price": values["value"] <= 0,
        "rate": values["value"] <= 0,
        "level": values["value"] < 0,
        "percent": values["value"] < -100,
    }[spec.unit_kind]
    for row in values[impossible].itertuples():
        issues.append(
            _issue(
                slug,
                row.date,
                "impossible_value",
                "error",
                row.value,
                f"out of bounds for {spec.unit_kind} unit",
            )
        )

    if len(values) >= config.min_points_for_outliers:
        series = values.set_index("date")["value"]
        z = robust_z(_changes(series, spec.unit_kind).dropna())
        for when, score in z[z.abs() > config.suspicious_z].items():
            issues.append(
                _issue(
                    slug,
                    when,
                    "suspicious_change",
                    "warning",
                    series[when],
                    f"robust z={score:.1f} on period-over-period change",
                )
            )

    if not values.empty and freq in STALE_PERIODS:
        lag_periods = (today - values["date"].max()).days / FREQ_DAYS[freq]
        if lag_periods > STALE_PERIODS[freq]:
            issues.append(
                _issue(
                    slug,
                    values["date"].max(),
                    "stale",
                    "info",
                    detail=f"last observation {lag_periods:.0f} {freq} periods ago",
                )
            )

    return pd.DataFrame(issues, columns=ISSUE_COLUMNS)


def summarize_series(df: pd.DataFrame, spec: SeriesSpec, issues: pd.DataFrame) -> dict:
    data = df.assign(date=pd.to_datetime(df["date"], errors="coerce")).dropna(subset=["date"])
    present = data.dropna(subset=["value"])
    counts = issues["check"].value_counts()
    n_missing = int(counts.get("missing_value", 0) + counts.get("missing_period", 0))
    span = len(present) + n_missing
    return {
        "series": spec.slug,
        "source": spec.source,
        "frequency": spec.frequency,
        "unit": spec.unit,
        "start": present["date"].min() if not present.empty else pd.NaT,
        "end": present["date"].max() if not present.empty else pd.NaT,
        "n_obs": len(present),
        "n_missing": n_missing,
        "missing_pct": round(100 * n_missing / span, 1) if span else np.nan,
        "n_errors": int((issues["severity"] == "error").sum()),
        "n_flagged": int((issues["check"] == "suspicious_change").sum()),
        "is_target": spec.is_target,
    }


def run_quality_checks(
    observations: pd.DataFrame, specs: list[SeriesSpec], config: QualityConfig | None = None
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Check every catalog series present in ``observations``. Returns (summary, issues)."""
    summaries, all_issues = [], []
    for spec in specs:
        df = observations.loc[observations["series"] == spec.slug, ["date", "value"]]
        if df.empty:
            continue
        issues = check_series(df, spec, config)
        all_issues.append(issues)
        summaries.append(summarize_series(df, spec, issues))
    summary = pd.DataFrame(summaries)
    issues = pd.concat(all_issues, ignore_index=True) if all_issues else pd.DataFrame(columns=ISSUE_COLUMNS)
    # Per-series tables that are empty or all-NaT concatenate to object dtype; normalise.
    issues["date"] = pd.to_datetime(issues["date"])
    issues["value"] = pd.to_numeric(issues["value"])
    return summary, issues


def flag_observations(observations: pd.DataFrame, issues: pd.DataFrame) -> pd.DataFrame:
    """Return ``observations`` with a ``qc_flags`` column; no row is removed or altered."""
    keyed = (
        issues.dropna(subset=["date"])
        .groupby(["series", "date"])["check"]
        .agg(lambda s: ";".join(sorted(set(s))))
    )
    out = observations.copy()
    out["qc_flags"] = [keyed.get((s, d), "") for s, d in zip(out["series"], out["date"], strict=True)]
    return out
