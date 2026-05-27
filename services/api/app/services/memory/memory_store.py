from __future__ import annotations

import json
import re
import time
import uuid
from pathlib import Path

from app.services.memory.models import (
    ChatHistoryFile,
    ChatHistoryMessage,
    MemoryEntry,
    MemoryFile,
)
from app.services.memory.paths import (
    AI_MEMORY_PATH,
    CHAT_HISTORY_PATH,
    DATA_DIR,
    USER_MEMORY_PATH,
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


class ChatHistoryStore:
    def load(self) -> ChatHistoryFile:
        raw = _read_json(CHAT_HISTORY_PATH, {"version": 1, "totalRounds": 0, "messages": []})
        return ChatHistoryFile.model_validate(raw)

    def save(self, data: ChatHistoryFile) -> None:
        _write_json(CHAT_HISTORY_PATH, data.model_dump(by_alias=True))

    def append_user(
        self,
        content: str,
        *,
        images: list[str] | None = None,
        task_id: str | None = None,
        episode_ids: list[str] | None = None,
    ) -> ChatHistoryMessage:
        data = self.load()
        round_no = data.total_rounds + 1
        msg = ChatHistoryMessage(
            id=str(uuid.uuid4()),
            round=round_no,
            role="user",
            content=content.strip(),
            createdAt=int(time.time() * 1000),
            images=list(images or []),
            taskId=task_id,
            episodeIds=list(episode_ids or []),
        )
        data.messages.append(msg)
        self.save(data)
        return msg

    def append_assistant(
        self,
        content: str,
        images: list[str] | None = None,
        *,
        task_id: str | None = None,
        episode_ids: list[str] | None = None,
    ) -> ChatHistoryMessage:
        data = self.load()
        round_no = data.total_rounds + 1
        msg = ChatHistoryMessage(
            id=str(uuid.uuid4()),
            round=round_no,
            role="assistant",
            content=content.strip(),
            createdAt=int(time.time() * 1000),
            images=images or [],
            taskId=task_id,
            episodeIds=list(episode_ids or []),
        )
        data.messages.append(msg)
        data.total_rounds = round_no
        self.save(data)
        return msg

    def get_recent_turns(self, n: int) -> list[tuple[str, str]]:
        """Return (role, content) pairs for the last n rounds (含进行中的轮次)."""
        from app.services.chat_attachments import enrich_user_message_for_agent

        data = self.load()
        if n <= 0 or not data.messages:
            return []
        max_round = max(m.round for m in data.messages)
        min_round = max(1, max_round - n + 1)
        turns: list[tuple[str, str]] = []
        for msg in data.messages:
            if min_round <= msg.round <= max_round:
                content = msg.content
                if msg.role == "user" and msg.images:
                    content = enrich_user_message_for_agent(content, msg.images)
                turns.append((msg.role, content))
        return turns

    def current_round(self) -> int:
        data = self.load()
        if not data.messages:
            return 1
        return max(m.round for m in data.messages)

    def total_rounds(self) -> int:
        return self.load().total_rounds

    def _has_assistant_for_round(self, data: ChatHistoryFile, round_no: int) -> bool:
        return any(m.role == "assistant" and m.round == round_no for m in data.messages)

    def rollback_pending_user_turn(self, *, task_id: str | None = None) -> bool:
        """移除末尾未配对的 user 消息，避免中断后残留进下一轮上下文。"""
        data = self.load()
        if not data.messages:
            return False
        last = data.messages[-1]
        if last.role != "user":
            return False
        if task_id is not None and last.task_id != task_id:
            return False
        if self._has_assistant_for_round(data, last.round):
            return False
        data.messages.pop()
        data.total_rounds = max(
            (m.round for m in data.messages if m.role == "assistant"),
            default=0,
        )
        self.save(data)
        return True

    def finalize_pending_user_turn(
        self,
        assistant_content: str,
        *,
        task_id: str | None = None,
    ) -> bool:
        """为末尾未配对的 user 补上 assistant，闭合本轮。"""
        data = self.load()
        if not data.messages:
            return False
        last = data.messages[-1]
        if last.role != "user":
            return False
        if task_id is not None and last.task_id != task_id:
            return False
        if self._has_assistant_for_round(data, last.round):
            return False
        self.append_assistant(
            assistant_content.strip(),
            task_id=task_id or last.task_id,
            episode_ids=last.episode_ids or None,
        )
        return True

    def to_api_messages(self) -> list[dict]:
        return self.load().to_api_messages()


chat_history_store = ChatHistoryStore()
