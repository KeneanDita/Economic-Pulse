"""FastAPI prediction service (Issue #19).

Run:  uv run uvicorn economic_pulse.api.main:app --reload
Docs: http://localhost:8000/docs
"""

from __future__ import annotations

import json
import logging
import time
import uuid
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from economic_pulse import __version__
from economic_pulse.api import schemas as s
from economic_pulse.api.service import DataService, InvalidRequest, NoData, NotFound
from economic_pulse.config import Settings, get_settings
from economic_pulse.ingestion import catalog
from economic_pulse.models.forecasting.baselines import DESCRIPTIONS

log = logging.getLogger("economic_pulse.api")

INTERVAL_METHOD = (
    "Empirical: quantiles of this model's past rolling-origin forecast errors at the same "
    "horizon, added to the point forecast. No distributional assumption."
)


class JsonFormatter(logging.Formatter):
    """One JSON object per line, so logs can be parsed and searched."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        payload.update(getattr(record, "extra_fields", {}))
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def _configure_logging() -> None:
    if any(isinstance(h.formatter, JsonFormatter) for h in log.handlers):
        return
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    log.propagate = False


def _error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}})


ERRORS = {404: {"model": s.ErrorResponse}, 422: {"model": s.ErrorResponse}, 503: {"model": s.ErrorResponse}}


# Paths the SPA fallback must never answer: unknown API routes stay JSON 404s.
_BACKEND_PREFIXES = ("api/", "health", "docs", "redoc", "openapi.json")


def _mount_frontend(app: FastAPI, dist: Path) -> None:
    """Serve the built React app: real files as-is, any other path gets index.html
    so client-side routes (e.g. /forecasts) survive a page reload."""
    root = dist.resolve()
    index = root / "index.html"

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith(_BACKEND_PREFIXES):
            return _error(404, "not_found", "Not Found")
        candidate = (root / path).resolve()
        if path and candidate.is_relative_to(root) and candidate.is_file():
            # Hashed build assets never change; index.html must always be revalidated.
            cache = "public, max-age=31536000, immutable" if path.startswith("assets/") else "no-cache"
            return FileResponse(candidate, headers={"cache-control": cache})
        return FileResponse(index, headers={"cache-control": "no-cache"})


def create_app(settings: Settings | None = None) -> FastAPI:
    _configure_logging()
    settings = settings or get_settings()
    service = DataService(settings)
    app = FastAPI(
        title="EconomicPulse API",
        version=__version__,
        description=(
            "Ethiopian macroeconomic indicators, inflation forecasts, and anomaly flags. "
            "All dates are the first day of the period they describe."
        ),
    )
    app.state.service = service
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(settings.cors_origins),
            allow_methods=["GET"],
            allow_headers=["*"],
            expose_headers=["x-request-id"],
        )

    # ── middleware and error handling ─────────────────────────────────────
    @app.middleware("http")
    async def access_log(request: Request, call_next):
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            log.exception(
                "unhandled error",
                extra={"extra_fields": {"request_id": request_id, "path": request.url.path}},
            )
            response = _error(500, "internal_error", "Unexpected server error. See server logs.")
        response.headers["x-request-id"] = request_id
        log.info(
            "request",
            extra={
                "extra_fields": {
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "query": str(request.url.query),
                    "status": response.status_code,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                }
            },
        )
        return response

    @app.exception_handler(NotFound)
    async def _not_found(_r, exc):
        return _error(404, "not_found", str(exc))

    @app.exception_handler(InvalidRequest)
    async def _invalid(_r, exc):
        return _error(422, "invalid_request", str(exc))

    @app.exception_handler(NoData)
    async def _no_data(_r, exc):
        return _error(503, "no_data", str(exc))

    @app.exception_handler(RequestValidationError)
    async def _validation(_r, exc):
        detail = "; ".join(f"{'.'.join(str(p) for p in e['loc'][1:])}: {e['msg']}" for e in exc.errors())
        return _error(422, "invalid_request", detail)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_r, exc):
        return _error(
            exc.status_code, "not_found" if exc.status_code == 404 else "http_error", str(exc.detail)
        )

    # ── endpoints ─────────────────────────────────────────────────────────
    @app.get("/health", response_model=s.Health, tags=["system"])
    def health():
        snap = service.snapshot()
        obs = snap.observations
        return {
            "status": "ok",
            "version": __version__,
            "data_loaded": not obs.empty,
            "n_series": int(obs["series"].nunique()) if not obs.empty else 0,
            "latest_observation": obs["date"].max().date() if not obs.empty else None,
            "data_version": service.data_version(),
        }

    @app.get("/api/v1/indicators", response_model=list[s.Indicator], tags=["indicators"])
    def list_indicators(
        source: Annotated[str | None, Query(description="world_bank | fred | imf | local")] = None,
        frequency: Annotated[str | None, Query(description="annual | monthly | daily")] = None,
    ):
        rows = service.indicator_rows()
        if source:
            rows = [r for r in rows if r["source"] == source]
        if frequency:
            rows = [r for r in rows if r["frequency"] == frequency]
        return rows

    @app.get(
        "/api/v1/indicators/{slug}", response_model=s.SeriesResponse, responses=ERRORS, tags=["indicators"]
    )
    def get_indicator(
        slug: str,
        transform: s.Transform = s.Transform.level,
        start: date | None = None,
        end: date | None = None,
    ):
        if start and end and start > end:
            raise InvalidRequest("start must be on or before end")
        series, unit = service.series(slug, transform.value, start, end)
        return {
            "indicator": service.indicator(slug),
            "transform": transform,
            "unit": unit,
            "points": [{"date": d.date(), "value": float(v)} for d, v in series.items()],
        }

    @app.get("/api/v1/target", response_model=s.TargetResponse, responses=ERRORS, tags=["forecasting"])
    def get_target():
        y = service.target()
        spec = catalog.target()
        return {
            "name": "Ethiopia CPI inflation, year over year",
            "unit": "%",
            "source_series": spec.slug,
            "publication_lag_months": spec.publication_lag_months,
            "points": [
                {"date": d.date(), "value": float(v), "split": service.split_of(d)} for d, v in y.items()
            ],
        }

    @app.get("/api/v1/models", response_model=list[s.ModelInfo], tags=["forecasting"])
    def list_models():
        return [{"name": m, "description": DESCRIPTIONS[m.value], "kind": "baseline"} for m in s.ModelName]

    @app.get("/api/v1/forecasts", response_model=s.ForecastResponse, responses=ERRORS, tags=["forecasting"])
    def get_forecast(
        model: s.ModelName = s.ModelName.naive,
        horizons: Annotated[list[int], Query(description="Months ahead of the origin, 1-12")] = [1, 3, 6],  # noqa: B006
    ):
        bad = [h for h in horizons if not 1 <= h <= 12]
        if bad or not horizons:
            raise InvalidRequest(f"horizons must be between 1 and 12, got {bad or horizons}")
        result = service.forecast(model.value, horizons)
        return {
            "model": model,
            "model_description": DESCRIPTIONS[model.value],
            "interval_method": INTERVAL_METHOD,
            **result,
        }

    @app.get(
        "/api/v1/evaluation", response_model=s.EvaluationResponse, responses=ERRORS, tags=["forecasting"]
    )
    def get_evaluation(include_backtest: bool = False):
        return service.evaluation(include_backtest)

    @app.get("/api/v1/anomalies", response_model=list[s.Anomaly], responses=ERRORS, tags=["anomalies"])
    def list_anomalies(
        series: str | None = None,
        since: date | None = None,
        status: Annotated[str | None, Query(pattern="^(consistent with known event|unconfirmed)$")] = None,
    ):
        return service.anomalies(series, since, status)

    @app.get("/api/v1/quality", response_model=s.QualityResponse, tags=["data quality"])
    def get_quality():
        summary, issues = service.quality()
        records = summary.drop(columns=["unit", "is_target"], errors="ignore").to_dict("records")
        for r in records:
            for k in ("start", "end"):
                r[k] = None if r[k] is None or r[k] != r[k] else r[k].date()
            if r["missing_pct"] != r["missing_pct"]:
                r["missing_pct"] = None
        return {
            "generated_at": datetime.now(UTC),
            "checks": {str(k): int(v) for k, v in issues["check"].value_counts().items()},
            "series": records,
        }

    @app.get("/api/v1/news/summary", response_model=s.NewsSummary, tags=["news"])
    def news_summary():
        return {
            **service.news_summary(),
            "sentiment_available": False,
            "note": "Article metadata only. Sentiment scoring arrives with the NLP milestone (M5).",
        }

    dist = settings.frontend_dir
    if dist is not None and (dist / "index.html").is_file():
        _mount_frontend(app, dist)
        log.info("serving frontend", extra={"extra_fields": {"dir": str(dist)}})

    return app


app = create_app()
