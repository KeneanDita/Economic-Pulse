"""HTTP client with retries, request logging, and secret redaction.

Unlike the original script, failures raise :class:`FetchError` instead of returning ``None``:
callers decide what to do, and a failed fetch can never be mistaken for an empty dataset.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

log = logging.getLogger(__name__)

SECRET_PARAMS = frozenset({"api_key", "apikey", "key", "token"})
RETRY_STATUSES = (429, 500, 502, 503, 504)
USER_AGENT = "EconomicPulse-ingestion/0.1 (research project)"


class FetchError(RuntimeError):
    """Raised when a request fails after all retries, or returns an unusable body."""


def redact(params: dict[str, Any] | None) -> dict[str, Any]:
    """Return a copy of ``params`` with secret values replaced, safe to log or persist."""
    return {k: ("***" if k.lower() in SECRET_PARAMS else v) for k, v in (params or {}).items()}


@dataclass(frozen=True)
class RawResponse:
    """One HTTP response, kept verbatim so it can be archived as a raw snapshot."""

    url: str
    params: dict[str, Any]  # already redacted
    status: int
    content: bytes
    fetched_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def json(self) -> Any:
        import json

        try:
            return json.loads(self.content)
        except ValueError as exc:
            raise FetchError(f"Invalid JSON from {self.url}: {exc}") from exc


class HttpClient:
    def __init__(
        self,
        timeout: float = 45.0,
        retries: int = 4,
        backoff: float = 1.5,
        min_interval: float = 0.0,
        session: requests.Session | None = None,
    ) -> None:
        self.timeout = timeout
        self.min_interval = min_interval
        self._last_request = 0.0
        self.session = session or self._build_session(retries, backoff)

    @staticmethod
    def _build_session(retries: int, backoff: float) -> requests.Session:
        session = requests.Session()
        retry = Retry(
            total=retries,
            backoff_factor=backoff,
            status_forcelist=RETRY_STATUSES,
            allowed_methods=frozenset({"GET"}),
            respect_retry_after_header=True,
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        session.headers["User-Agent"] = USER_AGENT
        return session

    def get(
        self,
        url: str,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        min_interval: float | None = None,
    ) -> RawResponse:
        """GET ``url``. Raises :class:`FetchError` on network errors or non-2xx status."""
        interval = self.min_interval if min_interval is None else min_interval
        wait = interval - (time.monotonic() - self._last_request)
        if wait > 0:
            time.sleep(wait)

        safe_params = redact(params)
        started = time.monotonic()
        try:
            resp = self.session.get(url, params=params, headers=headers, timeout=self.timeout)
        except requests.RequestException as exc:
            # Exception messages from requests embed the full URL, query string included.
            log.error("GET %s %s failed: %s", url, safe_params, type(exc).__name__)
            raise FetchError(f"GET {url} failed: {type(exc).__name__}") from None
        finally:
            self._last_request = time.monotonic()

        elapsed_ms = (time.monotonic() - started) * 1000
        log.info("GET %s %s -> %s (%.0f ms)", url, safe_params, resp.status_code, elapsed_ms)
        if not resp.ok:
            raise FetchError(f"GET {url} returned HTTP {resp.status_code}")
        return RawResponse(url=url, params=safe_params, status=resp.status_code, content=resp.content)
