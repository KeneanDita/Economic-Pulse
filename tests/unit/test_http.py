import logging

import pytest
import requests

from economic_pulse.ingestion.http import FetchError, HttpClient


class _StubSession:
    def __init__(self, status=200, content=b"{}", exc=None):
        self.status, self.content, self.exc = status, content, exc

    def get(self, url, params=None, headers=None, timeout=None):
        if self.exc:
            raise self.exc
        resp = requests.Response()
        resp.status_code = self.status
        resp._content = self.content
        resp.url = url
        return resp


def test_http_error_status_raises_fetch_error():
    client = HttpClient(session=_StubSession(status=503))
    with pytest.raises(FetchError, match="HTTP 503"):
        client.get("https://example.org/x")


def test_network_error_does_not_leak_api_key(caplog):
    exc = requests.ConnectionError("Max retries exceeded with url: /x?api_key=s3cret")
    client = HttpClient(session=_StubSession(exc=exc))
    with caplog.at_level(logging.INFO), pytest.raises(FetchError) as info:
        client.get("https://example.org/x", params={"api_key": "s3cret"})
    assert "s3cret" not in str(info.value)
    assert "s3cret" not in caplog.text


def test_success_logs_redacted_params(caplog):
    client = HttpClient(session=_StubSession(content=b'{"ok": 1}'))
    with caplog.at_level(logging.INFO):
        resp = client.get("https://example.org/x", params={"api_key": "s3cret", "q": 1})
    assert resp.json() == {"ok": 1}
    assert resp.params == {"api_key": "***", "q": 1}
    assert "s3cret" not in caplog.text
