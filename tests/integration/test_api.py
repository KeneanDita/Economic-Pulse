import logging

import pytest
from fastapi.testclient import TestClient

from economic_pulse.api.main import create_app
from economic_pulse.ingestion import catalog


@pytest.fixture
def client(seeded_settings):
    logging.getLogger("economic_pulse.api").setLevel(logging.WARNING)
    return TestClient(create_app(seeded_settings))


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


# ── React frontend support ─────────────────────────────────────────────────
def test_cors_allows_dev_server_origin(client):
    r = client.get("/health", headers={"origin": "http://localhost:5173"})
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"
    other = client.get("/health", headers={"origin": "http://evil.example"})
    assert "access-control-allow-origin" not in other.headers


def test_cors_preflight(client):
    r = client.options(
        "/api/v1/target",
        headers={"origin": "http://localhost:5173", "access-control-request-method": "GET"},
    )
    assert r.status_code == 200 and r.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_no_frontend_mounted_without_build(client):
    assert client.get("/").status_code == 404


@pytest.fixture
def spa_client(seeded_settings, tmp_path):
    from dataclasses import replace

    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><div id=root></div>")
    (dist / "assets" / "app-abc123.js").write_text("console.log(1)")
    (tmp_path / "secret.txt").write_text("nope")
    logging.getLogger("economic_pulse.api").setLevel(logging.WARNING)
    return TestClient(create_app(replace(seeded_settings, frontend_dir=dist)))


def test_spa_serves_index_assets_and_client_routes(spa_client):
    root = spa_client.get("/")
    assert root.status_code == 200 and "id=root" in root.text
    assert root.headers["cache-control"] == "no-cache"
    asset = spa_client.get("/assets/app-abc123.js")
    assert asset.text == "console.log(1)" and "immutable" in asset.headers["cache-control"]
    deep = spa_client.get("/forecasts")  # client-side route: reload must still work
    assert deep.status_code == 200 and "id=root" in deep.text


def test_spa_does_not_shadow_api(spa_client):
    assert spa_client.get("/health").json()["status"] == "ok"
    missing = spa_client.get("/api/v1/nope")
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "not_found"
    assert spa_client.get("/openapi.json").json()["info"]["title"] == "EconomicPulse API"


def test_spa_blocks_path_traversal(spa_client):
    r = spa_client.get("/..%2Fsecret.txt")
    assert "nope" not in r.text
