# EconomicPulse: data ingestion

The single-file `ingestion.py` script has been replaced by the `economic_pulse.ingestion`
package and the `economic-pulse` CLI. The old script and its output were moved, not deleted, to
`data/raw/_legacy_2026-11-03/` (git-ignored).

## 1. Setup

```bash
uv sync                      # installs the package and dev tools
cp .env.example .env         # then set FRED_API_KEY (free; FRED is skipped without it)
```

## 2. Ingest

```bash
uv run economic-pulse ingest                     # World Bank, FRED, IMF, local files
uv run economic-pulse ingest --source imf fred   # selected sources
uv run economic-pulse ingest --series et_cpi_index_monthly
uv run economic-pulse ingest --source gdelt      # news; slow (≥5 s per request), run overnight
uv run economic-pulse ingest --full              # re-fetch full history, not incrementally
```

What each run does, per series:

1. **Fetch.** HTTP retries with backoff on 429/5xx. Each request is logged with API keys redacted.
2. **Parse and validate.** A failure or an empty or invalid payload marks the series `failed`.
   Nothing is written for it, and the rest of the run continues.
3. **Archive the raw response** in `data/raw/<source>/<series>/<timestamp>_<hash>.json`.
   Snapshots are append-only and never overwritten; byte-identical re-fetches are not stored
   twice.
4. **Merge into the tidy table** `data/interim/observations/<source>/<series>.csv`, keyed on
   (series, date).
   - Re-runs add no duplicates.
   - Revised source values replace old ones, and the old vintage stays in the raw archive.
5. **Incremental updates.** Monthly sources re-fetch only the last 24 months, so revisions are
   still caught. Set the window with `ECONOMIC_PULSE_REVISION_WINDOW_MONTHS`.

A JSON summary of every run is written to `data/raw/_runs/`.

## 3. Database (optional)

The tidy files are enough for notebooks. To use PostgreSQL:

```bash
docker compose up -d db                   # credentials from .env
uv run economic-pulse db upgrade          # Alembic migrations
uv run economic-pulse db load             # upsert tidy tables (idempotent)
# or in one step:  uv run economic-pulse ingest --to-db
```

Without `DATABASE_URL`, a local SQLite file `data/economic_pulse.db` is used.

## 4. Reports

```bash
uv run economic-pulse report
```

This writes `docs/data_dictionary.md` and the files in `reports/data_quality/`: the coverage and
quality report, a per-series summary, and every finding as CSV.

See [`docs/data_sources.md`](docs/data_sources.md) for source details, limitations, and the
target-selection decision.
