from __future__ import annotations

import json
import os
from typing import Any

DEFAULT_CONFIG: dict[str, Any] = {
    "min_free_percent": 15.0,
    "warn_free_percent": 25.0,
    "max_folder_mb": 2048.0,
    "warn_folder_mb": 1024.0,
    "max_file_mb": 500.0,
    "warn_file_mb": 200.0,
    "watched_folders": ["."],
    "backup_folder": ".",
    "max_age_days": 7,
    "request_timeout_sec": 5.0,
    "warn_response_ms": 1500.0,
    "sites": [],
}


def load_config(config_path: str | None = None) -> dict[str, Any]:
    """Load settings from config.json and merge with defaults."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    path = config_path or os.path.join(base_dir, "config.json")

    config = dict(DEFAULT_CONFIG)
    if not os.path.exists(path):
        return config

    with open(path, "r", encoding="utf-8") as file:
        data = json.load(file)

    if isinstance(data, dict):
        config.update(data)

    return config