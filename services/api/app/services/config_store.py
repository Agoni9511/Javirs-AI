from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.config.settings import reload_settings

_REPO_ROOT = Path(__file__).resolve().parents[3]
_LOCAL_CONFIG = _REPO_ROOT / "resources" / "config.local.json"


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    for key, value in override.items():
        if key in base and isinstance(base[key], dict) and isinstance(value, dict):
            _deep_merge(base[key], value)
        else:
            base[key] = value
    return base


def update_local_config(patch: dict[str, Any]) -> dict[str, Any]:
    if _LOCAL_CONFIG.is_file():
        data = json.loads(_LOCAL_CONFIG.read_text(encoding="utf-8"))
    else:
        data = {}

    merged = _deep_merge(data, patch)
    _LOCAL_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    _LOCAL_CONFIG.write_text(
        json.dumps(merged, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    reload_settings()
    return merged
