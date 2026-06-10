"""MCP Client：连接配置中的 MCP Server，对外提供 OpenAI tools 与 call_tool。"""

from __future__ import annotations

import inspect
import logging
import re
from contextlib import AsyncExitStack
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.types import ImageContent

from app.services.builtin_tools import BUILTIN_SERVER_ID, get_builtin_tools
from app.services.media_store import save_image, save_image_base64
from app.observability.trace import span

logger = logging.getLogger(__name__)

ToolHandler = Callable[[dict[str, Any]], Awaitable[Any] | Any]


@dataclass
class ToolCallOutcome:
    text: str
    image_urls: list[str] = field(default_factory=list)


def _openai_tool_name(server_id: str, tool_name: str) -> str:
    raw = f"{server_id}__{tool_name}"
    return re.sub(r"[^a-zA-Z0-9_-]", "_", raw)[:128]


def _parse_tool_result(result: Any) -> ToolCallOutcome:
    content = getattr(result, "content", None)
    if not content:
        return ToolCallOutcome(text=str(result) if result else "")

    parts: list[str] = []
    image_urls: list[str] = []

    for block in content:
        if isinstance(block, ImageContent):
            try:
                image_urls.append(save_image_base64(block.data, block.mimeType))
            except Exception as e:
                parts.append(f"（截图保存失败: {e}）")
            continue

        block_type = getattr(block, "type", None) or (
            block.get("type") if isinstance(block, dict) else None
        )

        if block_type == "image":
            data = getattr(block, "data", None) or (
                block.get("data") if isinstance(block, dict) else None
            )
            mime = getattr(block, "mimeType", None) or (
                block.get("mimeType") if isinstance(block, dict) else "image/png"
            )
            if data:
                try:
                    if isinstance(data, (bytes, bytearray)):
                        image_urls.append(save_image(bytes(data), mime or "image/png"))
                    else:
                        image_urls.append(save_image_base64(str(data), mime or "image/png"))
                except Exception as e:
                    parts.append(f"（截图保存失败: {e}）")
            continue

        text = getattr(block, "text", None)
        if text:
            parts.append(text)
        elif isinstance(block, dict) and block.get("text"):
            parts.append(str(block["text"]))

    text = "\n".join(parts) if parts else ""
    if image_urls:
        url_block = "\n".join(f"imageUrl: {u}" for u in image_urls)
        hint = (
            "【截图已保存；需要读界面文字时请调用 builtin__DescribeImage，"
            "参数 imageUrl 填下面任一 URL，勿空参】\n"
            f"{url_block}"
        )
        if not text.strip():
            text = hint
        else:
            text = f"{text}\n\n{hint}"
    return ToolCallOutcome(text=text, image_urls=image_urls)


class McpManager:
    def __init__(self) -> None:
        self._stack = AsyncExitStack()
        self._sessions: dict[str, ClientSession] = {}
        self._builtin_handlers: dict[str, ToolHandler] = {}
        # openai_name -> (server_id, mcp_tool_name, {description, parameters})
        self._tools: dict[str, tuple[str, str, dict[str, Any]]] = {}
        self._errors: dict[str, str] = {}
        self._started = False
        self._builtin_loaded = False

    @property
    def started(self) -> bool:
        return self._started

    def has_tools(self) -> bool:
        return bool(self._tools)

    def _connected_servers(self) -> list[str]:
        servers = list(self._sessions.keys())
        if self._builtin_loaded:
            servers.insert(0, BUILTIN_SERVER_ID)
        return servers

    def status(self) -> dict[str, Any]:
        return {
            "connected": self._connected_servers(),
            "toolCount": len(self._tools),
            "tools": [
                {
                    "name": name,
                    "server": meta[0],
                    "mcpTool": meta[1],
                    "description": (meta[2].get("description") or "").strip(),
                }
                for name, meta in self._tools.items()
            ],
            "errors": self._errors,
        }

    def get_openai_tools(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for openai_name, (_, _, meta) in self._tools.items():
            out.append(
                {
                    "type": "function",
                    "function": {
                        "name": openai_name,
                        "description": meta.get("description") or openai_name,
                        "parameters": meta.get("parameters")
                        or {"type": "object", "properties": {}},
                    },
                }
            )
        return out

    def register_builtin_tools(self) -> None:
        if self._builtin_loaded:
            return
        for tool in get_builtin_tools():
            openai_name = _openai_tool_name(BUILTIN_SERVER_ID, tool.name)
            self._tools[openai_name] = (
                BUILTIN_SERVER_ID,
                tool.name,
                {
                    "description": tool.description,
                    "parameters": tool.parameters,
                },
            )
            self._builtin_handlers[openai_name] = tool.handler
        self._builtin_loaded = True
        logger.info("Builtin MCP: %d tools registered", len(get_builtin_tools()))
        print(f"[MCP] builtin 已加载（{len(get_builtin_tools())} 个工具）", flush=True)

    async def initialize(
        self, servers: dict[str, dict[str, Any]], *, builtin_enabled: bool = True
    ) -> None:
        if self._started:
            return
        if builtin_enabled:
            self.register_builtin_tools()
        for server_id, cfg in servers.items():
            if cfg.get("type") == "builtin" or cfg.get("builtin") is True:
                continue
            if cfg.get("disabled") is True or cfg.get("enabled") is False:
                continue
            command = cfg.get("command")
            if not command:
                self._errors[server_id] = "缺少 command（暂仅支持 stdio）"
                continue
            try:
                print(f"[MCP] 连接 {server_id} ...", flush=True)
                await self._connect_stdio(
                    server_id,
                    command,
                    cfg.get("args") or [],
                    cfg.get("env"),
                )
                print(f"[MCP] {server_id} 已连接", flush=True)
            except Exception as e:
                logger.exception("MCP server %s failed", server_id)
                self._errors[server_id] = str(e)
                print(f"[MCP] {server_id} 失败: {e}", flush=True)
        self._started = True

    async def _connect_stdio(
        self,
        server_id: str,
        command: str,
        args: list[str],
        env: dict[str, str] | None,
    ) -> None:
        params = StdioServerParameters(
            command=command,
            args=args,
            env=env,
        )
        read, write = await self._stack.enter_async_context(stdio_client(params))
        session = await self._stack.enter_async_context(ClientSession(read, write))
        await session.initialize()
        self._sessions[server_id] = session

        listed = await session.list_tools()
        for tool in listed.tools:
            if tool.name == "read_file":
                logger.info("MCP %s: 跳过废弃工具 read_file", server_id)
                continue
            openai_name = _openai_tool_name(server_id, tool.name)
            schema = getattr(tool, "inputSchema", None) or {}
            if hasattr(schema, "model_dump"):
                schema = schema.model_dump()
            self._tools[openai_name] = (
                server_id,
                tool.name,
                {
                    "description": getattr(tool, "description", None) or "",
                    "parameters": dict(schema) if schema else {"type": "object", "properties": {}},
                },
            )

        logger.info("MCP %s: %d tools", server_id, len(listed.tools))

    async def _call_builtin(self, openai_name: str, arguments: dict[str, Any]) -> ToolCallOutcome:
        handler = self._builtin_handlers.get(openai_name)
        if not handler:
            return ToolCallOutcome(text=f"内置工具未注册: {openai_name}")
        try:
            result = handler(arguments)
            if inspect.isawaitable(result):
                result = await result
            if isinstance(result, ToolCallOutcome):
                return result
            return ToolCallOutcome(text=str(result) if result is not None else "（无输出）")
        except Exception as e:
            logger.exception("builtin tool %s failed", openai_name)
            return ToolCallOutcome(text=f"内置工具执行失败: {e}")

    async def call_tool(self, openai_name: str, arguments: dict[str, Any]) -> ToolCallOutcome:
        async with span(
            f"mcp.{openai_name}",
            f"工具 {openai_name}",
            tool=openai_name,
        ):
            return await self._call_tool_impl(openai_name, arguments)

    async def _call_tool_impl(
        self, openai_name: str, arguments: dict[str, Any]
    ) -> ToolCallOutcome:
        if openai_name not in self._tools:
            return ToolCallOutcome(text=f"未知工具: {openai_name}")
        server_id, mcp_name, _ = self._tools[openai_name]
        if server_id == BUILTIN_SERVER_ID:
            return await self._call_builtin(openai_name, arguments)

        session = self._sessions.get(server_id)
        if not session:
            return ToolCallOutcome(text=f"MCP 服务未连接: {server_id}")
        try:
            result = await session.call_tool(mcp_name, arguments)
            outcome = _parse_tool_result(result)
            if getattr(result, "isError", False):
                return ToolCallOutcome(text=f"工具错误: {outcome.text or result}")
            if not outcome.text and not outcome.image_urls:
                return ToolCallOutcome(text="（工具无输出）")
            return outcome
        except Exception as e:
            return ToolCallOutcome(text=f"调用工具失败: {e}")

    async def shutdown(self) -> None:
        self._sessions.clear()
        self._builtin_handlers.clear()
        self._tools.clear()
        self._errors.clear()
        self._started = False
        self._builtin_loaded = False
        await self._stack.aclose()
        self._stack = AsyncExitStack()


mcp_manager = McpManager()
