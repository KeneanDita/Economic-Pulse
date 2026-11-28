"""Dashboard tests: the real Streamlit app against an in-process API (no network, no server)."""

import logging

import httpx
import pytest
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from economic_pulse.api.main import create_app
from economic_pulse.config import find_project_root
from economic_pulse.dashboard import client as api_client
from economic_pulse.dashboard.client import ApiError

APP = str(find_project_root() / "src" / "economic_pulse" / "dashboard" / "app.py")


def _forwarding_transport(test_client: TestClient) -> httpx.MockTransport:
    """Route the dashboard's httpx calls to an in-process FastAPI app."""

    def handler(request: httpx.Request) -> httpx.Response:
        resp = test_client.get(request.url.path, params=request.url.params)
        return httpx.Response(resp.status_code, content=resp.content, headers=resp.headers)

    return httpx.MockTransport(handler)


@pytest.fixture(autouse=True)
def _fresh_cache():
    """st.cache_data is process-wide; without this, one test's API responses leak into the next."""
    import streamlit as st

    st.cache_data.clear()
    yield
    st.cache_data.clear()


@pytest.fixture
def live_api(seeded_settings, monkeypatch):
    logging.getLogger("economic_pulse.api").setLevel(logging.WARNING)
    monkeypatch.setattr(
        api_client, "transport", _forwarding_transport(TestClient(create_app(seeded_settings)))
    )
    yield


@pytest.fixture
def dead_api(monkeypatch):
    def refuse(request):
        raise httpx.ConnectError("refused", request=request)

    monkeypatch.setattr(api_client, "transport", httpx.MockTransport(refuse))
    yield


def test_client_maps_error_envelope(monkeypatch):
    body = {"error": {"code": "no_data", "message": "Target series has not been ingested."}}
    monkeypatch.setattr(
        api_client, "transport", httpx.MockTransport(lambda r: httpx.Response(503, json=body))
    )
    with pytest.raises(ApiError) as info:
        api_client.get("/api/v1/target")
    assert info.value.code == "no_data" and info.value.status == 503
    assert "economic-pulse ingest" in str(info.value)  # tells the user what to do


def test_client_maps_connection_failure(dead_api):
    with pytest.raises(ApiError, match="Cannot reach the EconomicPulse API") as info:
        api_client.get("/health")
    assert info.value.code == "unreachable"


def test_client_handles_non_json_errors(monkeypatch):
    monkeypatch.setattr(
        api_client, "transport", httpx.MockTransport(lambda r: httpx.Response(502, text="<html>"))
    )
    with pytest.raises(ApiError, match="HTTP 502"):
        api_client.get("/x")


def test_overview_renders_real_data(live_api):
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    assert at.title[0].value == "Ethiopian inflation at a glance"
    labels = [m.label for m in at.metric]
    assert any(label.startswith("Inflation, Jun 2024") for label in labels)
    assert any(label.startswith("Forecast for Oct 2024") for label in labels)  # Jun + 3-month lag + 1
    assert not at.error


def test_api_down_shows_message_not_traceback(dead_api):
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    assert any("Cannot reach the EconomicPulse API" in e.value for e in at.error)
