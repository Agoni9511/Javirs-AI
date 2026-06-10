"""Conversation orchestration entrypoints."""

from __future__ import annotations

import asyncio
from typing import Any

from app.config.settings import get_llm_config, get_mcp_config
from app.config.settings import get_prompts_config
from app.domains.conversation.context_builder import default_context_builder
from app.domains.conversation.history import ConversationHistoryService
from app.infrastructure.persistence.json.chat_history_repository import chat_history_store
from app.observability.trace import request_trace, span
from app.services.agent import run_with_tools
from app.services.llm import (
    ChatTurn,
    LlmDisabledError,
    LlmNotConfiguredError,
    chat_completion,
)
from app.services.memory.memory_optimizer import schedule_optimize_if_needed
from app.services.memory.episodic_reflector import schedule_chat_episode_reflect
from app.services.memory.episodic_selector import select_episodes
from app.services.memory.episodic_store import episodic_store
from app.services.memory.episodic_trace import ToolTraceCollector
from app.services.mcp_manager import mcp_manager
from app.services.reply_format import normalize_assistant_reply

ChatReply = tuple[str, bool, list[str], list[str]]
history_service = ConversationHistoryService(chat_history_store)


def get_history_for_ui() -> dict[str, Any]:
    return history_service.get_history_for_ui()


def abort_pending_turn() -> dict[str, Any]:
    return history_service.abort_pending_turn()


async def generate_reply_async(
    turns: list[ChatTurn],
    *,
    thinking_enabled: bool | None = None,
    reasoning_effort: str | None = None,
) -> ChatReply:
    text = ""
    for t in reversed(turns):
        if t.get("role") == "user":
            text = (t.get("content") or "").strip()
            break
    if not text:
        return "请输入一些内容。", False, [], []
    return await _generate_for_user_text(
        text,
        thinking_enabled=thinking_enabled,
        reasoning_effort=reasoning_effort,
    )


async def chat_turn(
    user_message: str,
    *,
    images: list[str] | None = None,
    thinking_enabled: bool | None = None,
    reasoning_effort: str | None = None,
) -> dict[str, Any]:
    text = user_message.strip()
    image_urls = [u.strip() for u in (images or []) if u and u.strip()]
    if not text and not image_urls:
        return {
            "reply": "请输入一些内容或附带图片。",
            "usedTools": False,
            "images": [],
            "thinking": [],
            "thinkingEnabled": False,
            "totalRounds": chat_history_store.total_rounds(),
            "messages": chat_history_store.to_api_messages(),
            "memoryOptimized": False,
        }

    display_text = text or ("（图片）" if image_urls else "")
    async with request_trace("chat", display_text):
        reply, used_tools, reply_images, thinking = await _generate_for_user_text(
            display_text,
            user_images=image_urls,
            persist=True,
            thinking_enabled=thinking_enabled,
            reasoning_effort=reasoning_effort,
        )
    memory_optimized = schedule_optimize_if_needed()

    cfg = get_llm_config()
    model = cfg.model if cfg.is_configured and cfg.enabled else None
    from app.services.llm import resolve_thinking_options

    extra_body, _ = resolve_thinking_options(cfg, thinking_enabled, reasoning_effort)
    thinking_mode = bool(extra_body.get("thinking"))

    return {
        "reply": reply,
        "model": model,
        "usedTools": used_tools,
        "images": reply_images,
        "thinking": thinking,
        "thinkingEnabled": thinking_mode,
        "totalRounds": chat_history_store.total_rounds(),
        "messages": chat_history_store.to_api_messages(),
        "memoryOptimized": memory_optimized,
    }


async def _generate_for_user_text(
    text: str,
    persist: bool = False,
    *,
    user_images: list[str] | None = None,
    channel_hint: str = "",
    plain_text_reply: bool = False,
    use_tools: bool | None = None,
    thinking_enabled: bool | None = None,
    reasoning_effort: str | None = None,
) -> ChatReply:
    cfg = get_llm_config()
    mcp_cfg = get_mcp_config()

    if not cfg.enabled:
        return (
            "LLM 已关闭。可在 resources/default-config.json 或 config.local.json "
            "中设置 llm.enabled 为 true。",
            False,
            [],
            [],
        )

    if not cfg.is_configured:
        return (
            "尚未配置大模型 API Key。\n\n"
            "任选一种方式：\n"
            "1. 环境变量 JARVIS_LLM_API_KEY\n"
            "2. 复制 resources/config.local.example.json → config.local.json，填写 llm.apiKey\n"
            "3. 在 services/api 下复制 .env.example → .env\n\n"
            f"当前默认模型：{cfg.model}（{cfg.base_url}）",
            False,
            [],
            [],
        )

    episodes: list = []
    episode_ids: list[str] = []
    user_msg = None

    if persist:
        use_tools_preview = mcp_cfg.enabled and mcp_manager.has_tools()
        episodes = select_episodes(text) if use_tools_preview else []
        episode_ids = [e.id for e in episodes]
        if episode_ids:
            episodic_store.record_usage(episode_ids)
        user_msg = chat_history_store.append_user(
            text,
            images=user_images,
            episode_ids=episode_ids,
        )
    else:
        episodes = select_episodes(text) if mcp_cfg.enabled and mcp_manager.has_tools() else []
        episode_ids = [e.id for e in episodes]

    extra = get_prompts_config().mcp_tools
    if channel_hint.strip():
        extra = channel_hint.strip() + "\n\n" + extra

    async with span("context.build", "构建上下文"):
        system = default_context_builder.build_system_prompt(
            extra,
            user_intent=text,
            preselected_episodes=episodes if episodes else None,
        )
        turns = default_context_builder.get_recent_chat_turns()

    if use_tools is None:
        use_tools = mcp_cfg.enabled and mcp_manager.has_tools()

    trace = ToolTraceCollector()

    try:
        if use_tools:
            async with span("agent.run", "Agent 工具推理", model=cfg.model):
                reply, used_tools, images, thinking = await run_with_tools(
                    turns,
                    cfg,
                    system_prompt=system,
                    thinking_enabled=thinking_enabled,
                    reasoning_effort=reasoning_effort,
                    on_tool_start=trace.on_tool_start,
                    on_tool_end=trace.on_tool_end,
                )
        else:
            async with span("llm.completion", "大模型推理", model=cfg.model):
                reply, thinking = await asyncio.to_thread(
                    chat_completion,
                    turns,
                    cfg,
                    system,
                    thinking_enabled,
                    reasoning_effort,
                )
            used_tools, images = False, []

        if persist:
            assistant_msg = chat_history_store.append_assistant(
                normalize_assistant_reply(reply, plain_text=plain_text_reply),
                images,
            )
            if episode_ids and used_tools:
                episodic_store.record_usage(episode_ids, success=True, increment_use=False)
            if used_tools and user_msg is not None and trace.tool_step_count() > 0:
                schedule_chat_episode_reflect(
                    text,
                    trace,
                    chat_rounds=[user_msg.round, assistant_msg.round],
                    chat_message_ids=[user_msg.id, assistant_msg.id],
                    success=True,
                )

        return (
            normalize_assistant_reply(reply, plain_text=plain_text_reply),
            used_tools,
            images,
            thinking,
        )
    except (LlmNotConfiguredError, LlmDisabledError) as e:
        return str(e), False, [], []
    except RuntimeError as e:
        if persist and user_msg is not None and trace.tool_step_count() > 0:
            schedule_chat_episode_reflect(
                text,
                trace,
                chat_rounds=[user_msg.round],
                chat_message_ids=[user_msg.id],
                success=False,
                error=str(e),
            )
        return f"调用大模型时出错：{e}", False, [], []
