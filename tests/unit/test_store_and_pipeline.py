import json

import pandas as pd
import pytest

from economic_pulse.ingestion import catalog
from economic_pulse.ingestion.http import FetchError, RawResponse
from economic_pulse.ingestion.pipeline import IngestionPipeline
from economic_pulse.ingestion.schema import SchemaError, normalize_observations
from economic_pulse.ingestion.store import RawStore, TidyStore
from tests.conftest import FakeClient, imf_payload, wb_payload


def _resp(body: dict) -> RawResponse:
    return RawResponse(url="https://x", params={}, status=200, content=json.dumps(body).encode())


def test_raw_store_never_overwrites_and_dedupes_identical_content(tmp_path):
    store = RawStore(tmp_path)
    first = store.save("imf", "s", [_resp({"a": 1})])
    same = store.save("imf", "s", [_resp({"a": 1})])
    changed = store.save("imf", "s", [_resp({"a": 2})])

    assert first.created and not same.created and changed.created
    assert same.path == first.path
    assert len(list((tmp_path / "imf" / "s").glob("*.json"))) == 2
    assert RawStore.load(first.path)[0].json() == {"a": 1}


def test_tidy_merge_is_idempotent_and_tracks_revisions(tmp_path):
    tidy = TidyStore(tmp_path)
    df = pd.DataFrame({"series": "s", "date": ["2020-01-01", "2020-02-01"], "value": [1.0, 2.0]})

    first = tidy.merge_observations("imf", "s", df)
    again = tidy.merge_observations("imf", "s", df)
    revised = tidy.merge_observations(
        "imf", "s", pd.DataFrame({"series": "s", "date": ["2020-02-01", "2020-03-01"], "value": [2.5, 3.0]})
    )

    assert (first.rows_added, again.rows_added, again.rows_revised) == (2, 0, 0)
    assert (revised.rows_added, revised.rows_revised, revised.rows_total) == (1, 1, 3)
    assert tidy.read_observations("imf", "s")["value"].tolist() == [1.0, 2.5, 3.0]


def test_normalize_rejects_conflicting_duplicates_and_bad_dates():
    with pytest.raises(SchemaError, match="Conflicting"):
        normalize_observations(pd.DataFrame({"series": "s", "date": ["2020-01-01"] * 2, "value": [1, 2]}))
    with pytest.raises(SchemaError, match="invalid dates"):
        normalize_observations(pd.DataFrame({"series": ["s"], "date": ["not-a-date"], "value": [1]}))


def _handler(fail_slugs=()):
    def handler(url, params):
        if any(s in url for s in fail_slugs):
            raise FetchError("boom")
        if "worldbank" in url:
            return wb_payload({2019: 1.0, 2020: 2.0})
        return imf_payload({"2020-M01": "100", "2020-M02": "101"})

    return handler


def test_pipeline_rerun_creates_no_duplicates(settings):
    pipe = IngestionPipeline(settings, client=FakeClient(_handler()))
    r1 = pipe.run(sources=["imf"])
    r2 = pipe.run(sources=["imf"])

    assert {r.status for r in r1.results} == {"ok"}
    assert {r.status for r in r2.results} == {"unchanged"}
    assert len(pipe.tidy.read_observations("imf", catalog.target().slug)) == 2
    snaps = list((settings.raw_dir / "imf" / catalog.target().slug).glob("*.json"))
    assert len(snaps) == 2  # incremental refetch uses different params -> its own snapshot


def test_pipeline_failure_writes_nothing_and_does_not_stop_run(settings):
    pipe = IngestionPipeline(settings, client=FakeClient(_handler(fail_slugs=["ETH.CPI._T"])))
    report = pipe.run(sources=["imf"])
    by_slug = {r.series: r for r in report.results}

    assert by_slug["et_cpi_index_monthly"].status == "failed"
    assert by_slug["et_cpi_food_index_monthly"].status == "ok"
    assert report.status == "partial"
    assert not (settings.raw_dir / "imf" / "et_cpi_index_monthly").exists()
    assert not pipe.tidy.obs_path("imf", "et_cpi_index_monthly").exists()
    assert list((settings.raw_dir / "_runs").glob("*.json"))


def test_pipeline_rejects_empty_payload_instead_of_writing_empty_data(settings):
    pipe = IngestionPipeline(settings, client=FakeClient(lambda *_: imf_payload({"2020-M01": None})))
    result = pipe.ingest_series(catalog.target())
    assert result.status == "failed"
    assert not pipe.tidy.obs_path("imf", catalog.target().slug).exists()


def test_fred_skipped_without_key(settings):
    from dataclasses import replace

    pipe = IngestionPipeline(replace(settings, fred_api_key=None), client=FakeClient(_handler()))
    report = pipe.run(sources=["fred"])
    assert {r.status for r in report.results} == {"skipped"}


def test_incremental_fetch_starts_inside_revision_window(settings):
    client = FakeClient(_handler())
    pipe = IngestionPipeline(settings, client=client)
    pipe.ingest_series(catalog.target())
    pipe.ingest_series(catalog.target())
    assert client.calls[0][1]["startPeriod"] == "1990-01"
    assert client.calls[1][1]["startPeriod"] == "2018-02"  # 2020-02 minus 24 months


def test_local_source_reads_nbe_file(settings):
    path = settings.external_dir / "nbe" / "nbe_exchange_rates.csv"
    path.parent.mkdir(parents=True)
    path.write_text("date,usd_buy,usd_sell\n2024-01-02,56.0,57.0\n2024-01-03,56.2,57.2\n")
    pipe = IngestionPipeline(settings, client=FakeClient(_handler()))
    result = pipe.ingest_series(catalog.get("et_nbe_usd_rate"))
    assert result.status == "ok"
    assert pipe.tidy.read_observations("local", "et_nbe_usd_rate")["value"].tolist() == [56.5, 56.7]
