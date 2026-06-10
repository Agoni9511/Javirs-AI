from __future__ import annotations

import json
from pathlib import Path
from threading import RLock
from typing import Any

from app.domains.perception.models import PerceptionEvent, PerceptionEventFile
from app.services.memory.paths import DATA_DIR

PERCEPTION_EVENTS_PATH = DATA_DIR / "perception-events.json"
_perception_lock = RLock()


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


class JsonPerceptionEventRepository:
    def __init__(self, path: Path | None = None) -> None:
        self._path = path or PERCEPTION_EVENTS_PATH

    def load(self) -> PerceptionEventFile:
        raw = _read_json(self._path, {"version": 1, "events": []})
        return PerceptionEventFile.model_validate(raw)

    def save(self, data: PerceptionEventFile) -> None:
        _write_json(self._path, data.model_dump())

    def append(self, event: PerceptionEvent) -> PerceptionEvent:
        with _perception_lock:
            data = self.load()
            data.events.append(event)
            data.events = data.events[-200:]
            self.save(data)
            return event

    def list_recent(self, limit: int = 24) -> list[PerceptionEvent]:
        data = self.load()
        return list(reversed(data.events[-max(1, limit) :]))


perception_event_repository = JsonPerceptionEventRepository()
