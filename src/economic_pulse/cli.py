"""Command-line entry point: ``economic-pulse <command>``.

Commands
  ingest   fetch sources, archive raw snapshots, update tidy tables (optionally the database)
  db       apply database migrations (``db upgrade``) or load tidy tables (``db load``)
  report     write the data dictionary and the data coverage & quality report
  baselines  backtest the baseline forecasters (rolling origin, validation window)
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import UTC, datetime

from economic_pulse.config import get_settings
from economic_pulse.utils.logging import configure_logging

log = logging.getLogger("economic_pulse")


def _cmd_ingest(args: argparse.Namespace) -> int:
    from economic_pulse.ingestion.pipeline import (
        ALL_SOURCES,
        DEFAULT_SOURCES,
        IngestionPipeline,
        load_into_database,
    )

    settings = get_settings()
    sources = (
        DEFAULT_SOURCES if not args.source else ALL_SOURCES if "all" in args.source else tuple(args.source)
    )
    news_start = datetime.fromisoformat(args.news_start).replace(tzinfo=UTC) if args.news_start else None
    report = IngestionPipeline(settings).run(
        sources, incremental=not args.full, series=args.series, news_start=news_start
    )

    width = max((len(r.series) for r in report.results), default=10)
    print(f"\n{'source':<11} {'series':<{width}} {'status':<9} {'rows':>6} {'new':>5} {'rev':>4}  note")
    for r in report.results:
        print(
            f"{r.source:<11} {r.series:<{width}} {r.status:<9} {r.rows_total:>6} "
            f"{r.rows_added:>5} {r.rows_revised:>4}  {r.message}"
        )
    print(f"\nRun status: {report.status}")

    if args.to_db:
        counts = load_into_database(settings, report)
        print(f"Database: {counts}")
    return 1 if report.status == "failed" else 0


def _cmd_db(args: argparse.Namespace) -> int:
    settings = get_settings()
    if args.action == "upgrade":
        from alembic import command
        from alembic.config import Config

        cfg = Config(str(settings.project_root / "alembic.ini"))
        cfg.set_main_option("script_location", str(settings.project_root / "migrations"))
        command.upgrade(cfg, args.revision)
        print(f"Database migrated to {args.revision}")
    elif args.action == "load":
        from economic_pulse.ingestion.pipeline import load_into_database

        print(f"Database: {load_into_database(settings)}")
    return 0


def _cmd_report(_args: argparse.Namespace) -> int:
    from economic_pulse.analysis.reports import write_reports
    from economic_pulse.ingestion.store import TidyStore

    settings = get_settings()
    tidy = TidyStore(settings.interim_dir)
    paths = write_reports(
        tidy.read_all_observations(),
        tidy.read_news(),
        settings.reports_dir / "data_quality",
        settings.project_root / "docs",
    )
    for p in paths:
        print(f"wrote {p.relative_to(settings.project_root)}")
    return 0


def _cmd_baselines(_args: argparse.Namespace) -> int:
    from economic_pulse.evaluation.baseline_report import run_baseline_evaluation, write_baseline_report
    from economic_pulse.ingestion.store import TidyStore

    settings = get_settings()
    obs = TidyStore(settings.interim_dir).read_all_observations()
    paths = write_baseline_report(obs, settings.reports_dir / "baselines")
    _, scores, meta = run_baseline_evaluation(obs)
    print(f"Validation {meta['evaluation_window'][0]} to {meta['evaluation_window'][1]}:")
    print(scores.to_string(index=False, float_format=lambda v: f"{v:.3f}"))
    for p in paths:
        print(f"wrote {p.relative_to(settings.project_root)}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    from economic_pulse.ingestion.pipeline import ALL_SOURCES

    parser = argparse.ArgumentParser(prog="economic-pulse", description=__doc__.splitlines()[0])
    parser.add_argument("-v", "--verbose", action="store_true")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("ingest", help="fetch data from sources")
    p.add_argument(
        "--source",
        nargs="+",
        choices=[*ALL_SOURCES, "all"],
        help="sources to fetch (default: all except gdelt)",
    )
    p.add_argument("--series", nargs="+", help="only these series slugs")
    p.add_argument("--full", action="store_true", help="re-fetch full history instead of incrementally")
    p.add_argument("--news-start", help="GDELT start date, YYYY-MM-DD (default: incremental from 2017-01-01)")
    p.add_argument("--to-db", action="store_true", help="also upsert into DATABASE_URL")
    p.set_defaults(func=_cmd_ingest)

    p = sub.add_parser("db", help="database management")
    p.add_argument("action", choices=["upgrade", "load"])
    p.add_argument("revision", nargs="?", default="head")
    p.set_defaults(func=_cmd_db)

    p = sub.add_parser("report", help="write data dictionary and data quality report")
    p.set_defaults(func=_cmd_report)

    p = sub.add_parser("baselines", help="backtest baseline forecasters on the validation window")
    p.set_defaults(func=_cmd_baselines)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    configure_logging(logging.DEBUG if args.verbose else logging.INFO)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
