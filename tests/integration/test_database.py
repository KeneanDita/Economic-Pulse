"""Database tests. Run against SQLite by default, and against PostgreSQL too when
``TEST_DATABASE_URL`` points at one (CI provides a Postgres service)."""

import os

import pandas as pd
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from economic_pulse.config import find_project_root
from economic_pulse.ingestion import catalog
from economic_pulse.ingestion.pipeline import IngestionPipeline, load_into_database
from economic_pulse.storage import repository as repo
from economic_pulse.storage.db import make_engine, session_scope
from tests.conftest import FakeClient, imf_payload

ROOT = find_project_root()
PG_URL = os.environ.get("TEST_DATABASE_URL")


@pytest.fixture(params=["sqlite", "postgres"])
def engine(request, tmp_path):
    if request.param == "postgres":
        if not PG_URL:
            pytest.skip("TEST_DATABASE_URL not set")
        url = PG_URL
    else:
        url = f"sqlite:///{tmp_path / 'db.sqlite'}"
    eng = make_engine(url)
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    cfg.attributes["database_url"] = url
    if request.param == "postgres":
        command.downgrade(cfg, "base")  # start from an empty schema
    command.upgrade(cfg, "head")
    yield eng
    command.downgrade(cfg, "base")
    eng.dispose()


def test_migration_creates_all_tables(engine):
    tables = set(inspect(engine).get_table_names())
    assert {"sources", "countries", "indicators", "observations", "news_articles", "ingestion_runs"} <= tables


def test_upserts_are_idempotent_and_capture_revisions(engine):
    df = pd.DataFrame(
        {
            "series": "et_cpi_index_monthly",
            "date": pd.to_datetime(["2020-01-01", "2020-02-01"]),
            "value": [100.0, None],
        }
    )
    with session_scope(engine) as s:
        ids = repo.sync_reference_data(s, catalog.ALL_SERIES)
        ids_again = repo.sync_reference_data(s, catalog.ALL_SERIES)
        assert ids == ids_again
        assert repo.upsert_observations(s, df, ids) == 2
        assert repo.upsert_observations(s, df, ids) == 0  # nothing changed
        df.loc[1, "value"] = 101.0
        assert repo.upsert_observations(s, df, ids) == 1  # one revision
        assert repo.count_observations(s, "et_cpi_index_monthly") == 2
        got = repo.get_observations(s, "et_cpi_index_monthly")
        assert got["value"].tolist() == [100.0, 101.0]


def test_foreign_keys_and_uniqueness_are_enforced(engine):
    with pytest.raises(IntegrityError), session_scope(engine) as s:
        s.execute(text("INSERT INTO observations (indicator_id, period_date) VALUES (99999, '2020-01-01')"))
    with session_scope(engine) as s:
        repo.sync_reference_data(s, catalog.ALL_SERIES)
    with pytest.raises(IntegrityError), session_scope(engine) as s:
        s.execute(text("INSERT INTO sources (code, name) VALUES ('imf', 'dup')"))


def test_unknown_series_is_rejected(engine):
    with session_scope(engine) as s:
        ids = repo.sync_reference_data(s, catalog.ALL_SERIES)
        with pytest.raises(KeyError):
            repo.upsert_observations(
                s,
                pd.DataFrame({"series": ["nope"], "date": [pd.Timestamp("2020-01-01")], "value": [1.0]}),
                ids,
            )


def test_news_dedup_by_url(engine):
    news = pd.DataFrame(
        {
            "url": ["https://a", "https://b"],
            "title": ["A", "B"],
            "published_at": pd.to_datetime(["2024-01-01", "2024-01-02"], utc=True),
            "domain": "x",
            "language": "English",
            "source_country": "Ethiopia",
            "query_label": "eth_inflation",
        }
    )
    with session_scope(engine) as s:
        repo.sync_reference_data(s, catalog.ALL_SERIES)
        assert repo.upsert_news(s, news) == 2
        assert repo.upsert_news(s, news) == 0


def test_end_to_end_ingest_then_load(settings):
    from dataclasses import replace

    url = f"sqlite:///{settings.data_dir / 'e2e.db'}"
    settings = replace(settings, database_url=url)
    pipe = IngestionPipeline(
        settings, client=FakeClient(lambda *_: imf_payload({"2020-M01": "100", "2020-M02": "101"}))
    )
    report = pipe.run(sources=["imf"])

    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    cfg.attributes["database_url"] = url
    command.upgrade(cfg, "head")

    assert load_into_database(settings, report)["observations_changed"] == 4
    assert load_into_database(settings, report)["observations_changed"] == 0
