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


def test_cors_and_frontend_settings_from_env(monkeypatch, tmp_path):
    from economic_pulse.config import DEFAULT_CORS_ORIGINS, get_settings

    monkeypatch.setenv("ECONOMIC_PULSE_ROOT", str(tmp_path))
    monkeypatch.delenv("ECONOMIC_PULSE_CORS_ORIGINS", raising=False)
    monkeypatch.delenv("ECONOMIC_PULSE_FRONTEND_DIR", raising=False)
    s = get_settings(env_file=tmp_path / "missing.env")
    assert s.cors_origins == DEFAULT_CORS_ORIGINS
    assert s.frontend_dir == tmp_path / "frontend" / "dist"

    monkeypatch.setenv("ECONOMIC_PULSE_CORS_ORIGINS", " https://a.example , https://b.example,")
    monkeypatch.setenv("ECONOMIC_PULSE_FRONTEND_DIR", str(tmp_path / "web"))
    s = get_settings(env_file=tmp_path / "missing.env")
    assert s.cors_origins == ("https://a.example", "https://b.example")
    assert s.frontend_dir == tmp_path / "web"

    monkeypatch.setenv("ECONOMIC_PULSE_CORS_ORIGINS", "")
    assert get_settings(env_file=tmp_path / "missing.env").cors_origins == ()
