from pathlib import Path

from economic_pulse.config import find_project_root, get_settings


def test_find_project_root_walks_up(tmp_path: Path):
    (tmp_path / "pyproject.toml").write_text("")
    nested = tmp_path / "a" / "b"
    nested.mkdir(parents=True)
    assert find_project_root(nested) == tmp_path


def test_settings_from_environment(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("ECONOMIC_PULSE_ROOT", str(tmp_path))
    monkeypatch.setenv("FRED_API_KEY", "  abc  ")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("ECONOMIC_PULSE_DATA_DIR", raising=False)
    s = get_settings()
    assert s.fred_api_key == "abc"
    assert s.raw_dir == tmp_path / "data" / "raw"
    assert s.database_url == f"sqlite:///{tmp_path / 'data' / 'economic_pulse.db'}"


def test_blank_fred_key_is_none(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("ECONOMIC_PULSE_ROOT", str(tmp_path))
    monkeypatch.setenv("FRED_API_KEY", " ")
    assert get_settings().fred_api_key is None
