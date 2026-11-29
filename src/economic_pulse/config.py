"""Runtime configuration, read from environment variables (and an optional ``.env`` file).

Nothing secret is hard-coded here: API keys and database credentials come from the
environment only. See ``.env.example`` for every supported variable.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


def find_project_root(start: Path | None = None) -> Path:
    """Return the nearest ancestor of ``start`` (default: cwd) that holds ``pyproject.toml``."""
    start = (start or Path.cwd()).resolve()
    for candidate in (start, *start.parents):
        if (candidate / "pyproject.toml").is_file():
            return candidate
    return start


DEFAULT_CORS_ORIGINS = ("http://localhost:5173", "http://127.0.0.1:5173")


@dataclass(frozen=True)
class Settings:
    project_root: Path
    data_dir: Path
    reports_dir: Path
    database_url: str
    fred_api_key: str | None
    http_timeout: float = 45.0
    http_retries: int = 4
    # How far back to re-fetch on incremental runs so that source revisions are captured.
    revision_window_months: int = 24
    # Browser origins allowed to call the API (the React dev server by default).
    cors_origins: tuple[str, ...] = DEFAULT_CORS_ORIGINS
    # Built React app (``npm run build`` in frontend/). Served at / when it exists.
    frontend_dir: Path | None = None

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def interim_dir(self) -> Path:
        return self.data_dir / "interim"

    @property
    def external_dir(self) -> Path:
        return self.data_dir / "external"


def get_settings(env_file: Path | None = None) -> Settings:
    """Build settings from the environment. ``.env`` in the project root is loaded if present."""
    root = Path(os.environ.get("ECONOMIC_PULSE_ROOT") or find_project_root())
    load_dotenv(env_file or root / ".env", override=False)

    data_dir = Path(os.environ.get("ECONOMIC_PULSE_DATA_DIR") or root / "data")
    reports_dir = Path(os.environ.get("ECONOMIC_PULSE_REPORTS_DIR") or root / "reports")
    database_url = os.environ.get("DATABASE_URL") or f"sqlite:///{data_dir / 'economic_pulse.db'}"
    fred_key = (os.environ.get("FRED_API_KEY") or "").strip() or None
    cors_env = os.environ.get("ECONOMIC_PULSE_CORS_ORIGINS")
    cors_origins = (
        tuple(o.strip() for o in cors_env.split(",") if o.strip())
        if cors_env is not None
        else DEFAULT_CORS_ORIGINS
    )
    frontend_dir = Path(os.environ.get("ECONOMIC_PULSE_FRONTEND_DIR") or root / "frontend" / "dist")

    return Settings(
        project_root=root,
        data_dir=data_dir,
        reports_dir=reports_dir,
        database_url=database_url,
        fred_api_key=fred_key,
        http_timeout=float(os.environ.get("ECONOMIC_PULSE_HTTP_TIMEOUT", 45)),
        http_retries=int(os.environ.get("ECONOMIC_PULSE_HTTP_RETRIES", 4)),
        revision_window_months=int(os.environ.get("ECONOMIC_PULSE_REVISION_WINDOW_MONTHS", 24)),
        cors_origins=cors_origins,
        frontend_dir=frontend_dir,
    )
