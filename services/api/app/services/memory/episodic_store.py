from __future__ import annotations

import json
import time
import uuid
from pathlib import Path

from app.services.memory.episodic_models import EpisodicEpisode, EpisodicMemoryFile
from app.services.memory.paths import DATA_DIR, EPISODIC_MEMORY_PATH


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


class EpisodicMemoryStore:
    def load(self) -> EpisodicMemoryFile:
        raw = _read_json(EPISODIC_MEMORY_PATH, {"version": 1, "entries": []})
        return EpisodicMemoryFile.model_validate(raw)

    def save(self, data: EpisodicMemoryFile) -> None:
        _write_json(EPISODIC_MEMORY_PATH, data.model_dump(by_alias=True))

    def active_entries(self) -> list[EpisodicEpisode]:
        return [e for e in self.load().entries if e.status == "active"]

    def get(self, episode_id: str) -> EpisodicEpisode | None:
        for entry in self.load().entries:
            if entry.id == episode_id:
                return entry
        return None

    def upsert(self, entry: EpisodicEpisode) -> EpisodicEpisode:
        data = self.load()
        replaced = False
        for i, existing in enumerate(data.entries):
            if existing.id == entry.id:
                data.entries[i] = entry
                replaced = True
                break
        if not replaced:
            data.entries.append(entry)
        self.save(data)
        return entry

    def archive(self, episode_id: str) -> None:
        data = self.load()
        for entry in data.entries:
            if entry.id == episode_id:
                entry.status = "archived"
                break
        self.save(data)

    def prune_active(self, max_entries: int) -> None:
        if max_entries <= 0:
            return
        data = self.load()
        active = [e for e in data.entries if e.status == "active"]
        if len(active) <= max_entries:
            return
        active.sort(
            key=lambda e: (
                e.use_count,
                e.last_used_at or 0,
                e.updated_at,
            ),
        )
        drop_ids = {e.id for e in active[: len(active) - max_entries]}
        for entry in data.entries:
            if entry.id in drop_ids:
                entry.status = "archived"
        self.save(data)

    def record_usage(
        self,
        episode_ids: list[str],
        *,
        success: bool = False,
        increment_use: bool = True,
    ) -> None:
        if not episode_ids:
            return
        now = int(time.time() * 1000)
        data = self.load()
        id_set = set(episode_ids)
        for entry in data.entries:
            if entry.id not in id_set:
                continue
            if increment_use:
                entry.use_count += 1
            if success:
                entry.success_count += 1
            entry.last_used_at = now
            entry.updated_at = now
        self.save(data)

    def merge_source_refs(
        self,
        episode_id: str,
        *,
        task_id: str | None = None,
        chat_rounds: list[int] | None = None,
        chat_message_ids: list[str] | None = None,
    ) -> None:
        data = self.load()
        for entry in data.entries:
            if entry.id != episode_id:
                continue
            if task_id:
                entry.source_task_id = task_id
            for r in chat_rounds or []:
                if r not in entry.source_chat_rounds:
                    entry.source_chat_rounds.append(r)
            for mid in chat_message_ids or []:
                if mid not in entry.source_chat_message_ids:
                    entry.source_chat_message_ids.append(mid)
            entry.updated_at = int(time.time() * 1000)
            break
        self.save(data)


episodic_store = EpisodicMemoryStore()
