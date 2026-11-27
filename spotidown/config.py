"""Persistent user settings stored in ``~/.spotidown/config.json``."""

import json
import logging
import os
from typing import Any, Dict

from spotidown.logger import APP_DIR

CONFIG_FILE = APP_DIR / "config.json"

DEFAULT_CONFIG: Dict[str, Any] = {
    "format": "mp3",
    "sponsorblock": True,
    "skip_existing": True,
    "smart_folders": False,
    "threads": 3,
}

logger = logging.getLogger("spotidown.config")


def load_config() -> Dict[str, Any]:
    """
    Return defaults merged with whatever is stored on disk.

    Unknown keys are dropped and values with the wrong type fall back to the
    default, so a hand-edited or stale file can never crash the CLI.
    """
    config = dict(DEFAULT_CONFIG)
    try:
        raw = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return config
    except (OSError, ValueError) as exc:
        logger.warning("Ignoring unreadable config file %s: %s", CONFIG_FILE, exc)
        return config

    if not isinstance(raw, dict):
        return config

    for key, default in DEFAULT_CONFIG.items():
        if key not in raw:
            continue
        value = raw[key]
        if isinstance(default, bool):
            if isinstance(value, bool):
                config[key] = value
        elif isinstance(default, int) and not isinstance(default, bool):
            if isinstance(value, int) and not isinstance(value, bool):
                config[key] = value
        elif isinstance(default, str):
            if isinstance(value, str):
                config[key] = value
    return config


def save_config(config: Dict[str, Any]) -> bool:
    """Write the settings file; returns False when it could not be written."""
    data = {key: config.get(key, default) for key, default in DEFAULT_CONFIG.items()}
    try:
        CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = CONFIG_FILE.with_suffix(".json.tmp")
        tmp_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        os.replace(tmp_path, CONFIG_FILE)
    except OSError as exc:
        logger.warning("Could not save settings to %s: %s", CONFIG_FILE, exc)
        return False
    return True
