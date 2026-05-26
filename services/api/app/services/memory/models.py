from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

MemoryCategory = Literal[
    "identity",
    "habit",
    "preference",
    "event_recent",
    "event_old",
    "context",
    "style",
    "capability",
    "boundary",
]
MemoryStatus = Literal["active", "archived"]
MemoryScope = Literal["user", "assistant"]


class MemoryEntry(BaseModel):
    id: str
    scope: MemoryScope
    content: str
    category: MemoryCategory
    priority: int = 50
    status: MemoryStatus = "active"
    habit_strength: float | None = Field(default=None, alias="habitStrength")
    source_rounds: list[int] = Field(default_factory=list, alias="sourceRounds")
    created_at: int = Field(alias="createdAt")
    updated_at: int = Field(alias="updatedAt")
    last_mentioned_round: int = Field(default=0, alias="lastMentionedRound")
    expires_at: int | None = Field(default=None, alias="expiresAt")

    model_config = {"populate_by_name": True}


class MemoryFile(BaseModel):
    version: int = 1
    last_optimized_round: int = Field(default=0, alias="lastOptimizedRound")
    entries: list[MemoryEntry] = Field(default_factory=list)

    model_config = {"populate_by_name": True}


class ChatHistoryMessage(BaseModel):
    id: str
    round: int
    role: Literal["user", "assistant"]
    content: str
    created_at: int = Field(alias="createdAt")
    images: list[str] = Field(default_factory=list)
    task_id: str | None = Field(default=None, alias="taskId")
    episode_ids: list[str] = Field(default_factory=list, alias="episodeIds")

    model_config = {"populate_by_name": True}


class ChatHistoryFile(BaseModel):
    version: int = 1
    total_rounds: int = Field(default=0, alias="totalRounds")
    messages: list[ChatHistoryMessage] = Field(default_factory=list)

    model_config = {"populate_by_name": True}

    def to_api_messages(self) -> list[dict[str, Any]]:
        return [m.model_dump(by_alias=True) for m in self.messages]
