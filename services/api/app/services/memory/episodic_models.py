from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

EpisodicCategory = Literal[
    "daily_ops",
    "file_open",
    "app_launch",
    "terminal",
    "window_ui",
    "filesystem",
    "wechat",
    "misc",
]
EpisodicStatus = Literal["active", "archived"]


class EpisodicEpisode(BaseModel):
    """单次可复用的工具操作经验（情景记忆）。"""

    id: str
    category: EpisodicCategory = "daily_ops"
    title: str
    summary: str
    reuse_hint: str = Field(default="", alias="reuseHint")
    recommended: list[str] = Field(default_factory=list)
    anti_patterns: list[str] = Field(default_factory=list, alias="antiPatterns")
    tags: list[str] = Field(default_factory=list)
    status: EpisodicStatus = "active"
    use_count: int = Field(default=0, alias="useCount")
    success_count: int = Field(default=0, alias="successCount")
    source_task_id: str | None = Field(default=None, alias="sourceTaskId")
    source_chat_rounds: list[int] = Field(default_factory=list, alias="sourceChatRounds")
    source_chat_message_ids: list[str] = Field(
        default_factory=list,
        alias="sourceChatMessageIds",
    )
    created_at: int = Field(alias="createdAt")
    updated_at: int = Field(alias="updatedAt")
    last_used_at: int | None = Field(default=None, alias="lastUsedAt")

    model_config = {"populate_by_name": True}

    def inject_text(self) -> str:
        parts = [f"[{self.category}] {self.title}", self.summary.strip()]
        if self.reuse_hint.strip():
            parts.append(f"适用：{self.reuse_hint.strip()}")
        if self.recommended:
            parts.append("推荐：" + "；".join(self.recommended[:4]))
        if self.anti_patterns:
            parts.append("避免：" + "；".join(self.anti_patterns[:4]))
        return "\n".join(parts)


class EpisodicMemoryFile(BaseModel):
    version: int = 1
    entries: list[EpisodicEpisode] = Field(default_factory=list)

    model_config = {"populate_by_name": True}
