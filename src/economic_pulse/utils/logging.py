"""Logging setup shared by the CLI and scripts."""

from __future__ import annotations

import logging

_FORMAT = "%(asctime)s %(levelname)-8s %(name)s: %(message)s"


def configure_logging(level: int | str = logging.INFO) -> None:
    logging.basicConfig(level=level, format=_FORMAT, datefmt="%Y-%m-%d %H:%M:%S")
    # urllib3 logs every retry at WARNING with the full URL (which can contain API keys).
    logging.getLogger("urllib3").setLevel(logging.ERROR)
