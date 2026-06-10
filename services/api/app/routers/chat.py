from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, model_validator

from app.domains.conversation import service as chat_service

router = APIRouter(tags=["chat"])


class ChatMessage(BaseModel):
    role: Literal["user", "assistant", "system"]
    content: str = Field(..., min_length=1, max_length=32000)


class ChatRequest(BaseModel):
    message: str | None = None
    messages: list[ChatMessage] | None = None
    images: list[str] = Field(default_factory=list)
    thinking_enabled: bool | None = Field(default=None, alias="thinkingEnabled")
    reasoning_effort: str | None = Field(default=None, alias="reasoningEffort")

    model_config = {"populate_by_name": True}

    @model_validator(mode="after")
    def normalize_messages(self) -> "ChatRequest":
        if self.messages is not None:
            return self
        has_text = bool(self.message and self.message.strip())
        has_images = bool(self.images)
        if has_text or has_images:
            return self
        raise ValueError("请提供 messages、message 或 images")

    def resolved_messages(self) -> list[ChatMessage]:
        if self.messages is None:
            raise ValueError("messages 未提供")
        return self.messages


class ChatResponse(BaseModel):
    reply: str
    model: str | None = None
    usedTools: bool = False
    mcpConnected: list[str] = []
    images: list[str] = []
    thinking: list[str] = []
    thinkingEnabled: bool = False
    totalRounds: int = 0
    messages: list[dict[str, Any]] = Field(default_factory=list)
    memoryOptimized: bool = False


class ChatHistoryResponse(BaseModel):
    totalRounds: int
    messages: list[dict[str, Any]]


@router.get("/chat/history", response_model=ChatHistoryResponse)
def get_chat_history() -> ChatHistoryResponse:
    data = chat_service.get_history_for_ui()
    return ChatHistoryResponse(**data)


@router.post("/chat/abort", response_model=ChatHistoryResponse)
def abort_chat() -> ChatHistoryResponse:
    """中断进行中的对话：保留 user，写入「已停止生成」闭合本轮。"""
    data = chat_service.abort_pending_turn()
    return ChatHistoryResponse(**data)


@router.post("/chat", response_model=ChatResponse)
async def chat(body: ChatRequest) -> ChatResponse:
    from app.config.settings import get_llm_config
    from app.services.mcp_manager import mcp_manager

    connected = list(mcp_manager.status().get("connected", []))

    if body.messages is None and (body.message or body.images):
        text = (body.message or "").strip()
        images = [u.strip() for u in body.images if u and u.strip()]
        result = await chat_service.chat_turn(
            text,
            images=images,
            thinking_enabled=body.thinking_enabled,
            reasoning_effort=body.reasoning_effort,
        )
        return ChatResponse(mcpConnected=connected, **result)

    if body.messages is None:
        raise HTTPException(400, "请提供 messages 或 message")

    if body.resolved_messages()[-1].role != "user":
        raise HTTPException(400, "messages 最后一条须为 user")

    turns = [m.model_dump() for m in body.resolved_messages()]
    reply, used_tools, images, thinking = await chat_service.generate_reply_async(
        turns,
        thinking_enabled=body.thinking_enabled,
        reasoning_effort=body.reasoning_effort,
    )

    cfg = get_llm_config()
    from app.services.llm import resolve_thinking_options

    extra_body, _ = resolve_thinking_options(
        cfg, body.thinking_enabled, body.reasoning_effort
    )
    model = cfg.model if cfg.is_configured and cfg.enabled else None
    history = chat_service.get_history_for_ui()
    return ChatResponse(
        reply=reply,
        model=model,
        usedTools=used_tools,
        mcpConnected=connected,
        images=images,
        thinking=thinking,
        thinkingEnabled=bool(extra_body.get("thinking")),
        totalRounds=history["totalRounds"],
        messages=history["messages"],
    )
