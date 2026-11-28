"""Data access and computation behind the API.

Reads the tidy store (the same files the pipeline writes) and caches derived results.
The cache is keyed on a *data version* (latest file modification time), so a new ingestion
run is picked up on the next request without restarting the server.
"""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import cached_property
from pathlib import Path

import pandas as pd

from economic_pulse.analysis.data_quality import run_quality_checks
from economic_pulse.analysis.events import nearest_event
from economic_pulse.config import Settings
from economic_pulse.evaluation import splits
from economic_pulse.evaluation.backtest import HORIZONS, rolling_origin_forecasts, score
from economic_pulse.ingestion import catalog
from economic_pulse.ingestion.catalog import SeriesSpec
from economic_pulse.ingestion.store import TidyStore
from economic_pulse.models.forecasting.baselines import (
    BASELINES,
    empirical_interval,
    forecast,
    latest_origin,
)
from economic_pulse.preprocessing.cleaning import build_target, mom_inflation, series_frame, yoy_inflation

INTERVAL_WARMUP_MONTHS = 36  # first backtest origin for interval errors: 3 years into the data


class NotFound(LookupError):
    pass


class InvalidRequest(ValueError):
    pass


class NoData(RuntimeError):
    pass


@dataclass
class Snapshot:
    """Everything derived from one version of the data."""

    version: str
    observations: pd.DataFrame
    news: pd.DataFrame
    _cache: dict = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def memo(self, key, fn):
        with self._lock:
            if key not in self._cache:
                self._cache[key] = fn()
            return self._cache[key]


class DataService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.tidy = TidyStore(settings.interim_dir)
        self._snapshot: Snapshot | None = None
        self._lock = threading.Lock()

    # ── data versioning ───────────────────────────────────────────────────
    def _data_files(self) -> list[Path]:
        files = list(self.tidy.obs_dir.glob("*/*.csv"))
        if self.tidy.news_path.is_file():
            files.append(self.tidy.news_path)
        return files

    def data_version(self) -> str | None:
        files = self._data_files()
        if not files:
            return None
        latest = max(f.stat().st_mtime for f in files)
        return f"{datetime.fromtimestamp(latest, UTC):%Y%m%dT%H%M%S}-{len(files)}"

    def snapshot(self) -> Snapshot:
        version = self.data_version()
        with self._lock:
            if self._snapshot is None or self._snapshot.version != version:
                self._snapshot = Snapshot(
                    version=version or "empty",
                    observations=self.tidy.read_all_observations(),
                    news=self.tidy.read_news(),
                )
            return self._snapshot

    # ── indicators ────────────────────────────────────────────────────────
    @cached_property
    def specs(self) -> dict[str, SeriesSpec]:
        return {s.slug: s for s in catalog.ALL_SERIES}

    def spec(self, slug: str) -> SeriesSpec:
        if slug not in self.specs:
            raise NotFound(f"Unknown indicator '{slug}'")
        return self.specs[slug]

    def indicator_rows(self) -> list[dict]:
        obs = self.snapshot().observations.dropna(subset=["value"])
        stats = obs.groupby("series")["date"].agg(["min", "max", "count"])
        rows = []
        for s in catalog.ALL_SERIES:
            st = stats.loc[s.slug] if s.slug in stats.index else None
            rows.append(
                {
                    "slug": s.slug,
                    "name": s.name,
                    "source": s.source,
                    "source_name": catalog.SOURCES[s.source]["name"],
                    "unit": s.unit,
                    "frequency": s.frequency,
                    "country": s.country,
                    "publication_lag_months": s.publication_lag_months,
                    "is_target": s.is_target,
                    "description": s.description,
                    "start": None if st is None else st["min"].date(),
                    "end": None if st is None else st["max"].date(),
                    "n_obs": 0 if st is None else int(st["count"]),
                }
            )
        return rows

    def indicator(self, slug: str) -> dict:
        self.spec(slug)
        return next(r for r in self.indicator_rows() if r["slug"] == slug)

    def series(self, slug: str, transform: str = "level", start=None, end=None) -> tuple[pd.Series, str]:
        spec = self.spec(slug)
        s = series_frame(self.snapshot().observations, slug)
        if s.empty:
            raise NoData(f"No data ingested for '{slug}'")
        unit = spec.unit
        if transform != "level":
            if spec.frequency != "monthly":
                raise InvalidRequest(
                    f"Transform '{transform}' needs a monthly series; '{slug}' is {spec.frequency}"
                )
            s = yoy_inflation(s) if transform == "yoy" else mom_inflation(s)
            unit = "% vs same month last year" if transform == "yoy" else "% vs previous month"
            s = s.dropna()
        if start is not None:
            s = s.loc[pd.Timestamp(start) :]
        if end is not None:
            s = s.loc[: pd.Timestamp(end)]
        return s, unit

    # ── target and forecasts ──────────────────────────────────────────────
    def target(self) -> pd.Series:
        snap = self.snapshot()
        y = snap.memo("target", lambda: build_target(snap.observations, catalog.target()))
        if y.empty:
            raise NoData("Target series has not been ingested (run `economic-pulse ingest --source imf`)")
        return y

    @staticmethod
    def split_of(when: pd.Timestamp) -> str:
        if when <= splits.TRAIN_END:
            return "train"
        return "validation" if when <= splits.VALIDATION_END else "test"

    def _interval_errors(self, model: str) -> pd.DataFrame:
        """Backtest errors over the whole history, for empirical prediction intervals."""
        snap = self.snapshot()
        y = self.target()
        lag = catalog.target().publication_lag_months

        def run():
            start = y.index.min() + pd.DateOffset(months=INTERVAL_WARMUP_MONTHS)
            return rolling_origin_forecasts(y, [model], range(1, 13), start, None, lag)

        return snap.memo(("interval_errors", model), run)

    def forecast(self, model: str, horizons: list[int]) -> dict:
        if model not in BASELINES:
            raise InvalidRequest(f"Unknown model '{model}'")
        y = self.target()
        lag = catalog.target().publication_lag_months
        origin = latest_origin(y, lag)
        errors = self._interval_errors(model)
        points = []
        for h in sorted(set(horizons)):
            period, value = forecast(y, origin, h, model, lag)
            iv = empirical_interval(errors.loc[errors["horizon"] == h, "error"], value)
            points.append(
                {
                    "horizon": h,
                    "period": period.date(),
                    "steps_beyond_last_observation": h + lag,
                    "forecast": value,
                    **iv,
                }
            )
        last = y.dropna()
        return {
            "origin": origin.date(),
            "last_observed_period": last.index.max().date(),
            "last_observed_value": float(last.iloc[-1]),
            "points": points,
        }

    def evaluation(self, include_backtest: bool) -> dict:
        snap = self.snapshot()
        y = self.target()
        lag = catalog.target().publication_lag_months

        def run():
            fc = rolling_origin_forecasts(
                y, BASELINES, HORIZONS, splits.VALIDATION_START, splits.VALIDATION_END, lag
            )
            fc = fc[fc["period"] <= splits.VALIDATION_END]
            return fc, score(fc, splits.train(y), lag)

        fc, scores = snap.memo("evaluation", run)
        best = scores.loc[scores.groupby("horizon")["MAE"].idxmin()].set_index("horizon")["model"].to_dict()
        out = {
            "evaluation_window": [f"{splits.VALIDATION_START:%Y-%m}", f"{splits.VALIDATION_END:%Y-%m}"],
            "publication_lag_months": lag,
            "scores": scores.to_dict("records"),
            "best_by_horizon": {int(k): v for k, v in best.items()},
        }
        if include_backtest:
            out["backtest"] = fc[["model", "horizon", "origin", "period", "forecast", "actual"]].to_dict(
                "records"
            )
        return out

    # ── quality and anomalies ─────────────────────────────────────────────
    def quality(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        snap = self.snapshot()
        return snap.memo("quality", lambda: run_quality_checks(snap.observations, list(catalog.ALL_SERIES)))

    def anomalies(self, series: str | None = None, since=None, status: str | None = None) -> list[dict]:
        if series is not None:
            self.spec(series)
        _, issues = self.quality()
        flags = issues[issues["check"] == "suspicious_change"]
        if series:
            flags = flags[flags["series"] == series]
        if since is not None:
            flags = flags[flags["date"] >= pd.Timestamp(since)]
        out = []
        for r in flags.sort_values("date", ascending=False).itertuples():
            spec = self.specs[r.series]
            event = nearest_event(r.date, spec.country, spec.frequency)
            m = re.search(r"z=(-?[\d.]+)", r.detail or "")
            item = {
                "series": r.series,
                "series_name": spec.name,
                "date": r.date.date(),
                "value": None if pd.isna(r.value) else float(r.value),
                "method": "robust z-score of period-over-period change (|z| > 6)",
                "score": float(m.group(1)) if m else None,
                "detail": r.detail,
                "known_event": event,
                "status": "consistent with known event" if event else "unconfirmed",
            }
            if status is None or item["status"] == status:
                out.append(item)
        return out

    # ── news ──────────────────────────────────────────────────────────────
    def news_summary(self) -> dict:
        news = self.snapshot().news
        if news.empty:
            return {
                "n_articles": 0,
                "first": None,
                "last": None,
                "by_month": [],
                "by_query": {},
                "by_language": {},
            }
        monthly = news.set_index("published_at").resample("MS").size()
        return {
            "n_articles": len(news),
            "first": news["published_at"].min().to_pydatetime(),
            "last": news["published_at"].max().to_pydatetime(),
            "by_month": [{"date": d.date(), "value": float(v)} for d, v in monthly.items()],
            "by_query": {str(k): int(v) for k, v in news["query_label"].value_counts().items()},
            "by_language": {str(k): int(v) for k, v in news["language"].value_counts().items()},
        }
