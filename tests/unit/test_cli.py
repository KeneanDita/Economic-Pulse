"""CLI smoke tests."""

from economic_pulse import cli


def test_cli_parser_defaults():
    args = cli.build_parser().parse_args(["ingest"])
    assert args.source is None and not args.full and not args.to_db


def test_cli_report_runs_on_empty_data(tmp_path, monkeypatch, capsys):
    (tmp_path / "pyproject.toml").write_text("[project]\nname='x'\n")
    monkeypatch.setenv("ECONOMIC_PULSE_ROOT", str(tmp_path))
    for var in ("ECONOMIC_PULSE_DATA_DIR", "ECONOMIC_PULSE_REPORTS_DIR", "DATABASE_URL"):
        monkeypatch.delenv(var, raising=False)
    assert cli.main(["report"]) == 0
    assert (tmp_path / "docs" / "data_dictionary.md").is_file()
    report = (tmp_path / "reports" / "data_quality" / "data_quality_report.md").read_text()
    assert "Target series has not been ingested" in report
