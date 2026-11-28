import logging

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from economic_pulse.api.main import create_app
from economic_pulse.ingestion import catalog
from economic_pulse.ingestion.store import TidyStore


@pytest.fixture
def client(settings):
    tidy = TidyStore(settings.interim_dir)
    idx = pd.date_range("2001-01-01", "2024-06-01", freq="MS")
    rng = np.random.default_rng(1)
    cpi = 100 * np.exp(np.cumsum(0.01 + rng.normal(0, 0.005, len(idx))))
    cpi[90] *= 1.25  # one spike, so an anomaly exists
    tidy.merge_observations(
        "imf",
        catalog.target().slug,
        pd.DataFrame({"series": catalog.target().slug, "date": idx, "value": cpi}),
    )
    years = pd.date_range("2000-01-01", "2023-01-01", freq="YS")
    tidy.merge_observations(
        "world_bank",
        "et_gdp_growth_pct",
        pd.DataFrame({"series": "et_gdp_growth_pct", "date": years, "value": 8.0}),
    )
    tidy.merge_news(
        pd.DataFrame(
            {
                "url": ["https://a", "https://b"],
                "title": ["A", "B"],
                "published_at": pd.to_datetime(["2024-01-03", "2024-02-05"], utc=True),
                "domain": "x",
                "language": "English",
                "source_country": "Ethiopia",
                "query_label": "eth_inflation",
            }
        )
    )
    logging.getLogger("economic_pulse.api").setLevel(logging.WARNING)
    return TestClient(create_app(settings))


@pytest.fixture
def empty_client(settings):
    return TestClient(create_app(settings))


def test_health(client):
    body = client.get("/health").json()
    assert body["status"] == "ok" and body["data_loaded"] and body["n_series"] == 2


def test_indicators_list_and_filters(client):
    rows = client.get("/api/v1/indicators").json()
    assert len(rows) == len(catalog.ALL_SERIES)
    tgt = next(r for r in rows if r["is_target"])
    assert tgt["n_obs"] > 200 and tgt["publication_lag_months"] == 3
    assert {r["source"] for r in client.get("/api/v1/indicators?source=imf").json()} == {"imf"}


def test_indicator_series_transforms_and_dates(client):
    slug = catalog.target().slug
    level = client.get(f"/api/v1/indicators/{slug}?start=2020-01-01&end=2020-12-01").json()
    assert len(level["points"]) == 12
    yoy = client.get(f"/api/v1/indicators/{slug}?transform=yoy").json()
    assert yoy["unit"].startswith("%") and len(yoy["points"]) == 282 - 12  # first 12 months have no YoY


def test_target_has_splits(client):
    pts = client.get("/api/v1/target").json()["points"]
    assert {p["split"] for p in pts} == {"train", "validation", "test"}


def test_forecast_shape_and_intervals(client):
    body = client.get("/api/v1/forecasts?model=naive&horizons=1&horizons=6").json()
    assert body["origin"] == "2024-09-01"  # last CPI 2024-06 + 3-month lag
    assert [p["horizon"] for p in body["points"]] == [1, 6]
    p = body["points"][0]
    assert p["period"] == "2024-10-01" and p["steps_beyond_last_observation"] == 4
    assert p["lower_95"] <= p["lower_80"] <= p["forecast"] <= p["upper_80"] <= p["upper_95"]


def test_models_and_evaluation(client):
    assert {m["name"] for m in client.get("/api/v1/models").json()} == {
        "naive",
        "seasonal_naive",
        "historical_mean",
    }
    ev = client.get("/api/v1/evaluation?include_backtest=true").json()
    assert set(ev["best_by_horizon"]) == {"1", "3", "6"}
    assert all(b["period"] <= "2021-12-01" for b in ev["backtest"])  # test window untouched


def test_anomalies_and_quality(client):
    anomalies = client.get("/api/v1/anomalies").json()
    assert any(a["series"] == catalog.target().slug for a in anomalies)
    assert all(a["status"] in {"consistent with known event", "unconfirmed"} for a in anomalies)
    q = client.get("/api/v1/quality").json()
    assert {s["series"] for s in q["series"]} == {catalog.target().slug, "et_gdp_growth_pct"}


def test_news_summary(client):
    body = client.get("/api/v1/news/summary").json()
    assert body["n_articles"] == 2 and body["sentiment_available"] is False


@pytest.mark.parametrize(
    ("url", "status", "code"),
    [
        ("/api/v1/indicators/nope", 404, "not_found"),
        ("/api/v1/forecasts?horizons=0", 422, "invalid_request"),
        ("/api/v1/forecasts?model=magic", 422, "invalid_request"),
        ("/api/v1/indicators/et_gdp_growth_pct?transform=mom", 422, "invalid_request"),
        ("/api/v1/indicators/et_gdp_growth_pct?start=2020-01-01&end=2019-01-01", 422, "invalid_request"),
        ("/api/v1/anomalies?status=bogus", 422, "invalid_request"),
        ("/api/v1/anomalies?series=nope", 404, "not_found"),
        ("/no/such/route", 404, "not_found"),
    ],
)
def test_errors_use_one_envelope(client, url, status, code):
    r = client.get(url)
    assert r.status_code == status
    assert r.json()["error"]["code"] == code
    assert r.headers["x-request-id"]


def test_no_data_is_503_not_500(empty_client):
    assert empty_client.get("/health").json()["data_loaded"] is False
    r = empty_client.get("/api/v1/forecasts")
    assert r.status_code == 503 and r.json()["error"]["code"] == "no_data"


def test_openapi_documents_endpoints(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert {"/api/v1/forecasts", "/api/v1/anomalies", "/api/v1/indicators/{slug}"} <= set(paths)
