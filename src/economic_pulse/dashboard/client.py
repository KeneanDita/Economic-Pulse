"""Thin client for the EconomicPulse API, used by the dashboard.

The dashboard reads data only through the API, never from files. Every failure becomes an
:class:`ApiError` whose message a person can act on.
"""

from __future__ import annotations

import os
from typing import Any

import httpx

DEFAULT_URL = "http://localhost:8000"
# Tests swap this for an httpx.MockTransport that routes to an in-process API.
transport: httpx.BaseTransport | None = None


class ApiError(RuntimeError):
    def __init__(self, message: str, code: str = "api_error", status: int | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.status = status


def base_url() -> str:
    return os.environ.get("ECONOMIC_PULSE_API_URL", DEFAULT_URL).rstrip("/")


def get(path: str, params: dict[str, Any] | None = None, timeout: float = 30.0) -> Any:
    url = base_url()
    try:
        with httpx.Client(base_url=url, timeout=timeout, transport=transport) as http:
            resp = http.get(path, params=params)
    except httpx.ConnectError:
        raise ApiError(
            f"Cannot reach the EconomicPulse API at {url}. Start it with "
            "`uv run uvicorn economic_pulse.api.main:app`, or set ECONOMIC_PULSE_API_URL.",
            code="unreachable",
        ) from None
    except httpx.TimeoutException:
        raise ApiError(f"The API at {url} did not answer within {timeout:.0f} s.", code="timeout") from None
    except httpx.HTTPError as exc:
        raise ApiError(f"Request to the API failed: {type(exc).__name__}", code="transport") from None

    if resp.is_success:
        return resp.json()
    try:
        err = resp.json()["error"]
        message, code = err["message"], err["code"]
    except ValueError, KeyError, TypeError:
        message, code = f"HTTP {resp.status_code} from {path}", "http_error"
    if code == "no_data":
        message += " Run `uv run economic-pulse ingest` to load data."
    raise ApiError(message, code=code, status=resp.status_code)
