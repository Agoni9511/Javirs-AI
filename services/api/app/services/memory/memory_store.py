from __future__ import annotations

import json
import re
import time
import uuid
from pathlib import Path

from app.services.memory.models import (
    MemoryEntry,
    MemoryFile,
)
from app.services.memory.paths import (
    AI_MEMORY_PATH,
    CHAT_HISTORY_PATH,
    DATA_DIR,
    USER_MEMORY_PATH,
)
from app.infrastructure.persistence.json.chat_history_repository import (
    JsonChatHistoryRepository,
)


def _ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def _read_json(path: Path, default: dict) -> dict:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return default


def _write_json(path: Path, data: dict) -> None:
    _ensure_data_dir()
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


class MemoryStore:
    def load_user(self) -> MemoryFile:
        raw = _read_json(USER_MEMORY_PATH, {"version": 1, "lastOptimizedRound": 0, "entries": []})
        return MemoryFile.model_validate(raw)

    def load_ai(self) -> MemoryFile:
        raw = _read_json(AI_MEMORY_PATH, {"version": 1, "lastOptimizedRound": 0, "entries": []})
        return MemoryFile.model_validate(raw)

    def save_user(self, data: MemoryFile) -> None:
        _write_json(USER_MEMORY_PATH, data.model_dump(by_alias=True))

    def save_ai(self, data: MemoryFile) -> None:
        _write_json(AI_MEMORY_PATH, data.model_dump(by_alias=True))

    def active_entries(self, scope: str) -> list[MemoryEntry]:
        data = self.load_user() if scope == "user" else self.load_ai()
        return [e for e in data.entries if e.status == "active"]

    def upsert_entry(self, scope: str, entry: MemoryEntry) -> None:
        data = self.load_user() if scope == "user" else self.load_ai()
        replaced = False
        for i, existing in enumerate(data.entries):
            if existing.id == entry.id:
                data.entries[i] = entry
                replaced = True
                break
        if not replaced:
            data.entries.append(entry)
        if scope == "user":
            self.save_user(data)
        else:
            self.save_ai(data)

    def archive_entry(self, scope: str, entry_id: str) -> None:
        data = self.load_user() if scope == "user" else self.load_ai()
        for entry in data.entries:
            if entry.id == entry_id:
                entry.status = "archived"
                break
        if scope == "user":
            self.save_user(data)
        else:
            self.save_ai(data)

    def replace_entries(self, scope: str, entries: list[MemoryEntry], last_optimized_round: int) -> None:
        data = MemoryFile(
            version=1,
            last_optimized_round=last_optimized_round,
            entries=entries,
        )
        if scope == "user":
            self.save_user(data)
        else:
            self.save_ai(data)


memory_store = MemoryStore()


class ChatHistoryStore(JsonChatHistoryRepository):
    def __init__(self, path: Path | None = None) -> None:
        super().__init__(path or CHAT_HISTORY_PATH)
        self._path_override = path

    def load(self):
        if self._path_override is None:
            self._path = CHAT_HISTORY_PATH
        return super().load()

    def save(self, data):
        if self._path_override is None:
            self._path = CHAT_HISTORY_PATH
        super().save(data)


chat_history_store = ChatHistoryStore()
