from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from threading import RLock
from typing import Any

from app.services.memory.models import ChatHistoryFile, ChatHistoryMessage
from app.services.memory.paths import CHAT_HISTORY_PATH, DATA_DIR


def _ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def _read_json(path: Path, default: dict[str, Any]) -> dict[str, Any]:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return default


def _write_json(path: Path, data: dict[str, Any]) -> None:
    _ensure_data_dir()
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


_history_lock = RLock()


class JsonChatHistoryRepository:
    def __init__(self, path: Path | None = None) -> None:
        self._path = path or CHAT_HISTORY_PATH

    def load(self) -> ChatHistoryFile:
        raw = _read_json(self._path, {"version": 1, "totalRounds": 0, "messages": []})
        return ChatHistoryFile.model_validate(raw)

    def save(self, data: ChatHistoryFile) -> None:
        _write_json(self._path, data.model_dump(by_alias=True))

    def append_user(
        self,
        content: str,
        *,
        images: list[str] | None = None,
        task_id: str | None = None,
        episode_ids: list[str] | None = None,
    ) -> ChatHistoryMessage:
        with _history_lock:
            data = self.load()
            round_no = self._next_round_no(data)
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
        with _history_lock:
            data = self.load()
            round_no = self._assistant_round_no(data)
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

    def get_recent_turns(
        self,
        n: int,
        *,
        include_latest_pending: bool = True,
    ) -> list[tuple[str, str]]:
        from app.services.chat_attachments import enrich_user_message_for_agent

        data = self.load()
        if n <= 0 or not data.messages:
            return []
        max_round = max(m.round for m in data.messages)
        min_round = max(1, max_round - n + 1)
        pending_tail_indexes = self._pending_tail_indexes(data)
        latest_pending_index = max(pending_tail_indexes, default=None)
        turns: list[tuple[str, str]] = []
        for index, msg in enumerate(data.messages):
            if min_round <= msg.round <= max_round:
                if index in pending_tail_indexes:
                    if index != latest_pending_index:
                        continue
                    if not include_latest_pending:
                        continue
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

    def _next_round_no(self, data: ChatHistoryFile) -> int:
        return max((m.round for m in data.messages), default=0) + 1

    def _assistant_round_no(self, data: ChatHistoryFile) -> int:
        if data.messages:
            last = data.messages[-1]
            if last.role == "user" and not self._has_assistant_for_round(data, last.round):
                return last.round
        return self._next_round_no(data)

    def _pending_tail_indexes(self, data: ChatHistoryFile) -> set[int]:
        indexes: set[int] = set()
        for index in range(len(data.messages) - 1, -1, -1):
            msg = data.messages[index]
            if msg.role == "assistant":
                break
            indexes.add(index)
        return indexes

    def rollback_pending_user_turn(self, *, task_id: str | None = None) -> bool:
        with _history_lock:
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
        with _history_lock:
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

    def to_api_messages(self) -> list[dict[str, Any]]:
        return self.load().to_api_messages()


ChatHistoryStore = JsonChatHistoryRepository
chat_history_store = JsonChatHistoryRepository()
