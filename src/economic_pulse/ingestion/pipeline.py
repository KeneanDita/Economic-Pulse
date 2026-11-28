"""Ingestion orchestration.

For each series: fetch -> archive raw snapshot -> parse -> validate -> merge into tidy store
(-> optionally upsert into the database). Each series is isolated: a failure is logged and
reported, nothing is written for that series, and the rest of the run continues.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime

import pandas as pd

from economic_pulse.config import Settings
from economic_pulse.ingestion import catalog
from economic_pulse.ingestion.catalog import SeriesSpec
from economic_pulse.ingestion.http import FetchError, HttpClient, RawResponse
from economic_pulse.ingestion.schema import SchemaError, normalize_observations
from economic_pulse.ingestion.sources import fred, gdelt, imf, local, world_bank
from economic_pulse.ingestion.store import RawStore, TidyStore

log = logging.getLogger(__name__)

OBSERVATION_SOURCES = ("world_bank", "fred", "imf", "local")
ALL_SOURCES = (*OBSERVATION_SOURCES, "gdelt")
DEFAULT_SOURCES = OBSERVATION_SOURCES  # GDELT is slow (5 s/request); opt in explicitly
GDELT_DEFAULT_START = datetime(2017, 1, 1, tzinfo=UTC)


@dataclass
class SeriesResult:
    source: str
    series: str
    status: str  # ok | unchanged | skipped | failed
    rows_total: int = 0
    rows_added: int = 0
    rows_revised: int = 0
    snapshot: str | None = None
    message: str = ""


@dataclass
class IngestionReport:
    started_at: datetime
    finished_at: datetime | None = None
    results: list[SeriesResult] = field(default_factory=list)

    @property
    def failed(self) -> list[SeriesResult]:
        return [r for r in self.results if r.status == "failed"]

    @property
    def status(self) -> str:
        if not self.failed:
            return "success"
        return "failed" if len(self.failed) == len(self.results) else "partial"

    def to_dict(self) -> dict:
        return {
            "started_at": self.started_at.isoformat(),
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
            "status": self.status,
            "results": [asdict(r) for r in self.results],
        }


def _months_before(ts: pd.Timestamp, months: int) -> date:
    return (ts - pd.DateOffset(months=months)).date()


class IngestionPipeline:
    def __init__(self, settings: Settings, client: HttpClient | None = None) -> None:
        self.settings = settings
        self.client = client or HttpClient(timeout=settings.http_timeout, retries=settings.http_retries)
        self.raw = RawStore(settings.raw_dir)
        self.tidy = TidyStore(settings.interim_dir)

    # ── observation series ────────────────────────────────────────────────
    def _since(self, spec: SeriesSpec, incremental: bool) -> date | None:
        if not incremental:
            return None
        last = self.tidy.last_date(spec.source, spec.slug)
        # Re-fetch a trailing window so revised values are picked up.
        return None if last is None else _months_before(last, self.settings.revision_window_months)

    def _fetch(self, spec: SeriesSpec, incremental: bool) -> tuple[list[RawResponse], dict]:
        extra: dict = {}
        if spec.source == "world_bank":
            responses = world_bank.fetch(spec, self.client)
            extra["source_last_updated"] = world_bank.last_updated(responses)
        elif spec.source == "fred":
            if not self.settings.fred_api_key:
                raise _Skip("FRED_API_KEY not set")
            since = self._since(spec, incremental)
            extra["since"] = since
            responses = fred.fetch(spec, self.client, self.settings.fred_api_key, since=since)
        elif spec.source == "imf":
            since = self._since(spec, incremental)
            extra["since"] = since
            responses = imf.fetch(spec, self.client, since=since)
        elif spec.source == "local":
            try:
                responses = local.fetch(spec, self.settings.external_dir)
            except FileNotFoundError as exc:
                raise _Skip(f"local file not found: {exc}") from None
        else:
            raise ValueError(f"Unknown source {spec.source}")
        return responses, extra

    @staticmethod
    def _parse(spec: SeriesSpec, responses: list[RawResponse]) -> pd.DataFrame:
        parser = {"world_bank": world_bank.parse, "fred": fred.parse, "imf": imf.parse, "local": local.parse}
        return parser[spec.source](spec, responses)

    def ingest_series(self, spec: SeriesSpec, incremental: bool = True) -> SeriesResult:
        try:
            responses, extra = self._fetch(spec, incremental)
            # Parse and validate *before* archiving or merging anything.
            df = normalize_observations(self._parse(spec, responses))
            if df["value"].notna().sum() == 0:
                raise FetchError("response contained no non-missing observations")
            snap = self.raw.save(spec.source, spec.slug, responses, extra=extra)
            merge = self.tidy.merge_observations(spec.source, spec.slug, df)
        except _Skip as exc:
            log.warning("skip %s/%s: %s", spec.source, spec.slug, exc)
            return SeriesResult(spec.source, spec.slug, "skipped", message=str(exc))
        except (FetchError, SchemaError, KeyError, ValueError) as exc:
            log.error("FAILED %s/%s: %s", spec.source, spec.slug, exc)
            return SeriesResult(spec.source, spec.slug, "failed", message=str(exc))

        status = "ok" if (merge.rows_added or merge.rows_revised) else "unchanged"
        log.info(
            "%s/%s: %d rows (+%d new, %d revised)",
            spec.source,
            spec.slug,
            merge.rows_total,
            merge.rows_added,
            merge.rows_revised,
        )
        return SeriesResult(
            spec.source,
            spec.slug,
            status,
            merge.rows_total,
            merge.rows_added,
            merge.rows_revised,
            snapshot=str(snap.path.relative_to(self.settings.raw_dir)),
        )

    # ── news ──────────────────────────────────────────────────────────────
    def ingest_news(self, incremental: bool = True, start: datetime | None = None) -> list[SeriesResult]:
        results = []
        existing = self.tidy.read_news()
        for label in gdelt.QUERIES:
            since = start or GDELT_DEFAULT_START
            if incremental and start is None:
                mine = existing.loc[existing["query_label"] == label, "published_at"]
                if not mine.empty:
                    since = mine.max().to_pydatetime()
            slug = f"news_{label}"
            try:
                responses = gdelt.fetch(self.client, label, since)
                df = gdelt.parse(label, responses)
                snap = self.raw.save("gdelt", slug, responses, extra={"since": since})
                merge = self.tidy.merge_news(df)
            except (FetchError, ValueError) as exc:
                log.error("FAILED gdelt/%s: %s", label, exc)
                results.append(SeriesResult("gdelt", slug, "failed", message=str(exc)))
                continue
            results.append(
                SeriesResult(
                    "gdelt",
                    slug,
                    "ok" if merge.rows_added else "unchanged",
                    merge.rows_total,
                    merge.rows_added,
                    snapshot=str(snap.path.relative_to(self.settings.raw_dir)),
                )
            )
        return results

    # ── whole run ─────────────────────────────────────────────────────────
    def run(
        self,
        sources: Iterable[str] = DEFAULT_SOURCES,
        incremental: bool = True,
        series: Iterable[str] | None = None,
        news_start: datetime | None = None,
    ) -> IngestionReport:
        sources = tuple(sources)
        wanted = set(series) if series else None
        report = IngestionReport(started_at=datetime.now(UTC))
        for spec in catalog.ALL_SERIES:
            if spec.source in sources and (wanted is None or spec.slug in wanted):
                report.results.append(self.ingest_series(spec, incremental=incremental))
        if "gdelt" in sources:
            report.results.extend(self.ingest_news(incremental=incremental, start=news_start))
        report.finished_at = datetime.now(UTC)
        self._write_run_log(report)
        return report

    def _write_run_log(self, report: IngestionReport) -> None:
        runs = self.settings.raw_dir / "_runs"
        runs.mkdir(parents=True, exist_ok=True)
        path = runs / f"{report.started_at.strftime('%Y%m%dT%H%M%S%fZ')}.json"
        path.write_text(json.dumps(report.to_dict(), indent=2, default=str))


class _Skip(Exception):
    """Series intentionally not ingested (missing key or file). Not an error."""


def load_into_database(settings: Settings, report: IngestionReport | None = None) -> dict[str, int]:
    """Upsert every tidy table into the database configured by ``DATABASE_URL``."""
    from economic_pulse.storage import repository as repo
    from economic_pulse.storage.db import make_engine, session_scope

    tidy = TidyStore(settings.interim_dir)
    engine = make_engine(settings.database_url)
    counts = {"observations_changed": 0, "news_inserted": 0}
    with session_scope(engine) as session:
        ids = repo.sync_reference_data(session, catalog.ALL_SERIES)
        run = repo.start_run(session, ALL_SOURCES)
        # One transaction: on any error everything (including the run row) is rolled back.
        for spec in catalog.ALL_SERIES:
            df = tidy.read_observations(spec.source, spec.slug)
            counts["observations_changed"] += repo.upsert_observations(session, df, ids, run.id)
        counts["news_inserted"] = repo.upsert_news(session, tidy.read_news())
        summary = {**counts, "ingestion": report.to_dict() if report else None}
        repo.finish_run(session, run, report.status if report else "success", summary)
    engine.dispose()
    return counts
