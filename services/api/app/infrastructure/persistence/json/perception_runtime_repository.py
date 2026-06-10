from __future__ import annotations

import json
import time
from pathlib import Path
from threading import RLock
from typing import Any

from app.domains.perception.models import PerceptionRuntimeState
from app.services.memory.paths import DATA_DIR

PERCEPTION_RUNTIME_PATH = DATA_DIR / "perception-runtime.json"
_runtime_lock = RLock()


def _read_json(path: Path, default: dict[str, Any]) -> dict[str, Any]:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return default


def _write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


class JsonPerceptionRuntimeRepository:
    def __init__(self, path: Path | None = None) -> None:
        self._path = path or PERCEPTION_RUNTIME_PATH

    def load(self) -> PerceptionRuntimeState:
        raw = _read_json(
            self._path,
            {
                "mode": "manual",
                "autoInject": False,
                "captureWindowSeconds": 30,
                "channels": {
                    "screen": False,
                    "camera": False,
                    "microphone": False,
                    "system_audio": False,
                },
                "updatedAt": 0,
            },
        )
        return PerceptionRuntimeState.model_validate(raw)

    def save(self, state: PerceptionRuntimeState) -> PerceptionRuntimeState:
        with _runtime_lock:
            if state.updatedAt <= 0:
                state.updatedAt = int(time.time() * 1000)
            _write_json(self._path, state.model_dump())
            return state


perception_runtime_repository = JsonPerceptionRuntimeRepository()
