"""Logging setup for SpotiDown.

All modules log through ``logging.getLogger("spotidown.<module>")`` so a single
``setup_logging()`` call decides where messages go.
"""

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional

APP_DIR = Path.home() / ".spotidown"
LOG_DIR = APP_DIR / "logs"
LOG_FILE = LOG_DIR / "spotidown.log"

MAX_BYTES = 1024 * 1024
BACKUP_COUNT = 3

_configured = False


def get_logger(name: str) -> logging.Logger:
    """Return the module logger, namespaced under 'spotidown'."""
    if name.startswith("spotidown"):
        return logging.getLogger(name)
    return logging.getLogger(f"spotidown.{name}")


def setup_logging(verbose: bool = False) -> logging.Logger:
    """
    Attach a rotating file handler (always) and a stderr handler (verbose only).

    Safe to call many times: handlers are installed once.
    Returns the root 'spotidown' logger.
    """
    global _configured
    logger = logging.getLogger("spotidown")
    logger.setLevel(logging.DEBUG)
    logger.propagate = False

    if _configured:
        for handler in logger.handlers:
            if isinstance(handler, logging.StreamHandler) and not isinstance(
                handler, RotatingFileHandler
            ):
                handler.setLevel(logging.DEBUG if verbose else logging.WARNING)
        return logger

    logger.handlers.clear()

    file_handler: Optional[RotatingFileHandler]
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            LOG_FILE, maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT, encoding="utf-8"
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s")
        )
        logger.addHandler(file_handler)
    except OSError:
        # A read-only or locked home directory must never break the download itself.
        pass

    stream_handler = logging.StreamHandler(stream=sys.stderr)
    stream_handler.setLevel(logging.DEBUG if verbose else logging.WARNING)
    stream_handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
    logger.addHandler(stream_handler)

    _configured = True
    return logger