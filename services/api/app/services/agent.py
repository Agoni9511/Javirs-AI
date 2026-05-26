"""LLM + MCP tool calling 多轮编排。"""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from typing import Any

from openai import APIError, AsyncOpenAI

from app.config.settings import LlmConfig, get_llm_config, get_mcp_config
from app.services.llm import (
    ChatTurn,
    LlmDisabledError,
    LlmNotConfiguredError,
    _build_messages,
    apply_thinking_kwargs,
    assistant_message_for_history,
    message_reasoning,
)
from app.services.mcp_manager import mcp_manager

MCP_TOOL_SYSTEM = """
你已接入本机 MCP 工具。**禁止**声称「无法调用系统接口」或「只有文件读写」。

**内置工具（builtin，优先用于常见桌面操作，稳定可靠）：**
- builtin__OpenTerminal：打开可见的 PowerShell / CMD / Windows Terminal 窗口
- builtin__RunPowerShell：执行 PowerShell（visible=true 弹窗，false 后台并返回输出）
- builtin__LaunchApp：启动应用（powershell、cmd、wt、notepad 或 exe 路径）
- builtin__OpenPath：用资源管理器打开文件夹/文件

**视觉（Gemini / 百炼千问，由你决定是否调用；主对话仍用 DeepSeek）：**
- builtin__DescribeImage：理解图片并返回客观描述（截图后需要读界面/文字/按钮时再调，勿凭猜测）
- builtin__GenerateImage：按描述生成配图/设计草图（仅当用户明确要「生成/画一张图」时）

**windows-mcp（复杂 UI 自动化、截图）：**
- windows__App：从开始菜单启动（名称模糊匹配，不如 builtin__OpenTerminal 稳）
- windows__PowerShell：后台执行命令（无窗口）；要弹窗请用 builtin__OpenTerminal
- windows__Screenshot：快速截屏（优先）；需要可点击坐标树时用 windows__Snapshot
- filesystem__*：读写项目目录内文件

**微信 wechat__*（ClawBot / iLink 机器人，不是 PC 版微信客户端）：**
- wechat__get_messages：仅返回「发给该 ClawBot」的消息；message_count=0 表示 Bot 收件箱暂无新消息，**不等于**用户手机/PC 微信里没有未读。
- 用户要看「自己微信里谁发了消息、聊天列表、未读红点」：用 builtin__LaunchApp 或 windows__App 打开微信 → **一次** windows__Screenshot → 用工具结果里的 imageUrl 调用 builtin__DescribeImage；不要连拍多张 Snapshot，不要反复 get_messages。
- 未配置 wechat MCP 或未扫码登录时，直接说明限制，勿假装已读个人微信。
- 后台自动回复默认关闭；需要时在 config.local 开启 wechat.enabled / autoReply。

用户要打开 PowerShell/CMD/终端时，**必须**调用 builtin__OpenTerminal，不要只说已打开。
截图工具返回的文本里会带 imageUrl；DescribeImage **必须**传入该 URL，禁止空参调用。
生图请用 builtin__GenerateImage，不要声称无法绘图。
微信扫码登录 QR：%USERPROFILE%\\.mcp-wechat-server\\qrcode.png。
"""


def _client_async(cfg: LlmConfig) -> AsyncOpenAI:
    return AsyncOpenAI(
        api_key=cfg.api_key,
        base_url=cfg.base_url.rstrip("/"),
        timeout=cfg.timeout_seconds,
    )


def _finish_turn(
    msg: object, thinking_steps: list[str]
) -> tuple[str, list[str]]:
    """生成最终回复，并去掉与正文重复的末条思考。"""
    reasoning = message_reasoning(msg)
    text = (getattr(msg, "content", None) or "").strip()
    if reasoning:
        thinking_steps.append(reasoning)

    if text:
        return text, thinking_steps

    if reasoning:
        return reasoning, thinking_steps[:-1]

    return "（模型未返回文本内容）", thinking_steps


ToolStartCallback = Callable[[str, dict[str, Any]], Awaitable[None] | None]
ToolEndCallback = Callable[[str, bool, str], Awaitable[None] | None]


async def _maybe_await(fn: Callable[..., Any], *args: Any) -> None:
    result = fn(*args)
    if hasattr(result, "__await__"):
        await result


async def run_with_tools(
    turns: list[ChatTurn],
    cfg: LlmConfig | None = None,
    system_prompt: str | None = None,
    thinking_enabled: bool | None = None,
    reasoning_effort: str | None = None,
    max_tool_rounds: int | None = None,
    on_tool_start: ToolStartCallback | None = None,
    on_tool_end: ToolEndCallback | None = None,
    should_cancel: Callable[[], bool] | None = None,
) -> tuple[str, bool, list[str], list[str]]:
    """返回 (回复文本, 是否实际调用过工具, 图片 URL 列表, 各轮思考内容)。"""
    cfg = cfg or get_llm_config()
    mcp_cfg = get_mcp_config()

    if not cfg.enabled:
        raise LlmDisabledError("LLM 已关闭")
    if not cfg.is_configured:
        raise LlmNotConfiguredError("未配置 API Key")
    if not mcp_manager.has_tools():
        from app.services.llm import chat_completion

        reply, thinking = chat_completion(
            turns,
            cfg,
            system_prompt=system_prompt,
            thinking_enabled=thinking_enabled,
            reasoning_effort=reasoning_effort,
        )
        return reply, False, [], thinking

    tools = mcp_manager.get_openai_tools()
    base_system = system_prompt if system_prompt is not None else cfg.system_prompt.strip()
    base_system = base_system + MCP_TOOL_SYSTEM
    messages: list[dict[str, Any]] = _build_messages(turns, base_system)
    if messages[-1]["role"] != "user":
        raise ValueError("最后一条消息须为用户消息")

    client = _client_async(cfg)
    max_rounds = max_tool_rounds if max_tool_rounds is not None else mcp_cfg.max_tool_rounds
    used_tools = False
    user_images: list[str] = []
    thinking_steps: list[str] = []

    for _ in range(max_rounds):
        if should_cancel and should_cancel():
            return (
                "（任务已中断）",
                used_tools,
                user_images,
                thinking_steps,
            )

        kwargs: dict[str, Any] = {
            "model": cfg.model,
            "messages": messages,
            "temperature": cfg.temperature,
            "tools": tools,
            "tool_choice": "auto",
        }
        if cfg.max_tokens is not None:
            kwargs["max_tokens"] = cfg.max_tokens
        if cfg.top_p is not None:
            kwargs["top_p"] = cfg.top_p

        apply_thinking_kwargs(
            kwargs, cfg, thinking_enabled, reasoning_effort
        )

        try:
            response = await client.chat.completions.create(**kwargs)
        except APIError as e:
            raise RuntimeError(f"大模型请求失败: {e}") from e

        msg = response.choices[0].message
        tool_calls = msg.tool_calls

        if not tool_calls:
            reply, thinking_out = _finish_turn(msg, thinking_steps)
            return reply, used_tools, user_images, thinking_out

        used_tools = True
        reasoning = message_reasoning(msg)
        if reasoning:
            thinking_steps.append(reasoning)
        messages.append(assistant_message_for_history(msg))

        for tc in tool_calls:
            fn = tc.function
            try:
                args = json.loads(fn.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            if on_tool_start:
                await _maybe_await(on_tool_start, fn.name, args)
            outcome = await mcp_manager.call_tool(fn.name, args)
            user_images.extend(outcome.image_urls)
            ok = not outcome.text.startswith("工具错误:") and not outcome.text.startswith(
                "调用工具失败:"
            )
            if on_tool_end:
                await _maybe_await(on_tool_end, fn.name, ok, outcome.text)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": outcome.text,
                }
            )

    return (
        "（已达到工具调用轮次上限，请简化问题后重试）",
        used_tools,
        user_images,
        thinking_steps,
    )
