"""Repository functions: the only code that writes to or reads from the database.

All writes are upserts keyed on natural keys, so loading the same data twice is a no-op.
Works on PostgreSQL and SQLite (used in tests).
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from datetime import UTC, datetime

import pandas as pd
from sqlalchemy import Select, func, select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Session

from economic_pulse.ingestion.catalog import COUNTRIES, SOURCES, SeriesSpec
from economic_pulse.storage.models import (
    Country,
    Indicator,
    IngestionRun,
    NewsArticle,
    Observation,
    Source,
)

_CHUNK = 1000


def _insert(session: Session, model):
    dialect = session.get_bind().dialect.name
    if dialect == "postgresql":
        return postgresql.insert(model)
    if dialect == "sqlite":
        return sqlite.insert(model)
    raise NotImplementedError(f"Upserts not implemented for dialect {dialect!r}")


def _id_map(session: Session, model, key_col) -> dict:
    return {k: i for k, i in session.execute(select(key_col, model.id))}


def sync_reference_data(session: Session, specs: Iterable[SeriesSpec]) -> dict[str, int]:
    """Upsert sources, countries, and indicators from the catalog. Returns {slug: indicator_id}."""
    specs = list(specs)
    for code, meta in SOURCES.items():
        stmt = _insert(session, Source).values(code=code, name=meta["name"], base_url=meta["base_url"])
        session.execute(
            stmt.on_conflict_do_update(
                index_elements=["code"], set_={"name": stmt.excluded.name, "base_url": stmt.excluded.base_url}
            )
        )
    for iso3, name in COUNTRIES.items():
        stmt = _insert(session, Country).values(iso3=iso3, name=name)
        session.execute(
            stmt.on_conflict_do_update(index_elements=["iso3"], set_={"name": stmt.excluded.name})
        )

    source_ids = _id_map(session, Source, Source.code)
    country_ids = _id_map(session, Country, Country.iso3)
    for spec in specs:
        stmt = _insert(session, Indicator).values(
            slug=spec.slug,
            source_id=source_ids[spec.source],
            country_id=country_ids.get(spec.country) if spec.country else None,
            code=spec.code,
            name=spec.name,
            unit=spec.unit,
            frequency=spec.frequency,
            description=spec.description or None,
        )
        session.execute(
            stmt.on_conflict_do_update(
                index_elements=["slug"],
                set_={c: stmt.excluded[c] for c in ("name", "unit", "frequency", "description", "code")},
            )
        )
    session.flush()
    return _id_map(session, Indicator, Indicator.slug)


def start_run(session: Session, sources: Iterable[str]) -> IngestionRun:
    run = IngestionRun(sources=",".join(sources), status="running", started_at=datetime.now(UTC))
    session.add(run)
    session.flush()
    return run


def finish_run(session: Session, run: IngestionRun, status: str, summary: dict) -> None:
    run.status = status
    run.finished_at = datetime.now(UTC)
    run.summary = json.dumps(summary, default=str)
    session.flush()


def upsert_observations(
    session: Session, df: pd.DataFrame, indicator_ids: dict[str, int], run_id: int | None = None
) -> int:
    """Upsert tidy observations (columns: series, date, value). Returns rows inserted or changed."""
    if df.empty:
        return 0
    unknown = set(df["series"]) - set(indicator_ids)
    if unknown:
        raise KeyError(f"Series not in indicators table: {sorted(unknown)}")

    now = datetime.now(UTC)
    records = [
        {
            "indicator_id": indicator_ids[row.series],
            "period_date": row.date.date(),
            "value": None if pd.isna(row.value) else float(row.value),
            "ingestion_run_id": run_id,
            "first_seen_at": now,
            "updated_at": now,
        }
        for row in df.itertuples(index=False)
    ]
    changed = 0
    for i in range(0, len(records), _CHUNK):
        stmt = _insert(session, Observation).values(records[i : i + _CHUNK])
        stmt = stmt.on_conflict_do_update(
            index_elements=["indicator_id", "period_date"],
            set_={
                "value": stmt.excluded.value,
                "ingestion_run_id": stmt.excluded.ingestion_run_id,
                "updated_at": stmt.excluded.updated_at,
            },
            # Only touch rows whose value actually changed (a genuine revision).
            where=Observation.value.is_distinct_from(stmt.excluded.value),
        ).returning(Observation.id)
        # RETURNING yields only inserted or actually-updated rows; rowcount is unreliable
        # for multi-row statements on some drivers (psycopg reports -1).
        changed += len(session.execute(stmt).all())
    return changed


def upsert_news(session: Session, df: pd.DataFrame, source_code: str = "gdelt") -> int:
    if df.empty:
        return 0
    source_id = session.scalar(select(Source.id).where(Source.code == source_code))
    if source_id is None:
        raise KeyError(f"Unknown source {source_code!r}; call sync_reference_data first")
    records = [
        {
            "source_id": source_id,
            "url": r.url,
            "title": None if pd.isna(r.title) else r.title,
            "published_at": r.published_at.to_pydatetime(),
            "domain": None if pd.isna(r.domain) else r.domain,
            "language": None if pd.isna(r.language) else r.language,
            "source_country": None if pd.isna(r.source_country) else r.source_country,
            "query_label": None if pd.isna(r.query_label) else r.query_label,
        }
        for r in df.itertuples(index=False)
    ]
    inserted = 0
    for i in range(0, len(records), _CHUNK):
        stmt = _insert(session, NewsArticle).values(records[i : i + _CHUNK])
        stmt = stmt.on_conflict_do_nothing(index_elements=["url"]).returning(NewsArticle.id)
        inserted += len(session.execute(stmt).all())
    return inserted


def _observations_query(slug: str) -> Select:
    return (
        select(Observation.period_date, Observation.value)
        .join(Indicator, Observation.indicator_id == Indicator.id)
        .where(Indicator.slug == slug)
        .order_by(Observation.period_date)
    )


def get_observations(session: Session, slug: str, start=None, end=None) -> pd.DataFrame:
    query = _observations_query(slug)
    if start is not None:
        query = query.where(Observation.period_date >= pd.Timestamp(start).date())
    if end is not None:
        query = query.where(Observation.period_date <= pd.Timestamp(end).date())
    rows = session.execute(query).all()
    df = pd.DataFrame(rows, columns=["date", "value"])
    df["date"] = pd.to_datetime(df["date"])
    return df


def count_observations(session: Session, slug: str | None = None) -> int:
    query = select(func.count(Observation.id))
    if slug:
        query = query.join(Indicator).where(Indicator.slug == slug)
    return session.scalar(query) or 0
