"""Alembic environment. Connection string comes from DATABASE_URL, never from alembic.ini."""

from __future__ import annotations

from alembic import context

from economic_pulse.config import get_settings
from economic_pulse.storage.db import make_engine
from economic_pulse.storage.models import Base

config = context.config
target_metadata = Base.metadata


def _url() -> str:
    # Tests (and callers) may pass a URL explicitly via config attributes.
    return config.attributes.get("database_url") or get_settings().database_url


def run_migrations_offline() -> None:
    context.configure(url=_url(), target_metadata=target_metadata, literal_binds=True, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connection = config.attributes.get("connection")
    if connection is not None:
        _run(connection)
        return
    engine = make_engine(_url())
    with engine.connect() as conn:
        _run(conn)
    engine.dispose()


def _run(connection) -> None:
    # render_as_batch lets ALTER-style migrations work on SQLite too.
    context.configure(connection=connection, target_metadata=target_metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
