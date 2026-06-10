from __future__ import annotations

from typing import Protocol, Any


class ConversationHistoryRepository(Protocol):
    def total_rounds(self) -> int: ...

    def to_api_messages(self) -> list[dict[str, Any]]: ...


class ConversationHistoryService:
    def __init__(self, repository: ConversationHistoryRepository) -> None:
        self._repository = repository

    def get_history_for_ui(self) -> dict[str, Any]:
        return {
            "totalRounds": self._repository.total_rounds(),
            "messages": self._repository.to_api_messages(),
        }

    def abort_pending_turn(self) -> dict[str, Any]:
        """Keep raw history intact when generation is interrupted or fails."""
        return self.get_history_for_ui()
