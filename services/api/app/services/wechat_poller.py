"""微信消息后台轮询与自动回复。"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any

from app.config.settings import get_llm_config, get_wechat_config
from app.services.chat import _generate_for_user_text
from app.services.mcp_manager import mcp_manager
from app.services.memory import schedule_optimize_if_needed

logger = logging.getLogger(__name__)

GET_MESSAGES = "wechat__get_messages"
SEND_TEXT = "wechat__send_text_message"
SEND_TYPING = "wechat__send_typing"

WECHAT_CHANNEL_HINT = """
【微信通道】你正在通过微信 iLink Bot 自动回复对方。
- 回复会直接发到微信，适合手机阅读：短句、纯文本，不要 Markdown。
- 对方看不到桌面聊天窗口；若需截图/操作电脑，可说明「请在贾维斯桌面里操作」。
"""


@dataclass
class WechatPollerState:
    running: bool = False
    logged_in: bool | None = None
    last_poll_at: float | None = None
    last_error: str | None = None
    messages_handled: int = 0
    replies_sent: int = 0


class WechatPoller:
    def __init__(self) -> None:
        self._task: asyncio.Task[None] | None = None
        self._lock = asyncio.Lock()
        self._state = WechatPollerState()

    @property
    def state(self) -> WechatPollerState:
        return self._state

    def is_available(self) -> bool:
        cfg = get_wechat_config()
        return (
            cfg.enabled
            and cfg.auto_reply
            and "wechat" in mcp_manager.status().get("connected", [])
            and GET_MESSAGES in {t["name"] for t in mcp_manager.status().get("tools", [])}
        )

    def status_dict(self) -> dict[str, Any]:
        cfg = get_wechat_config()
        st = self._state
        return {
            "enabled": cfg.enabled,
            "autoReply": cfg.auto_reply,
            "pollIntervalSeconds": cfg.poll_interval_seconds,
            "available": self.is_available(),
            "running": st.running,
            "loggedIn": st.logged_in,
            "lastPollAt": st.last_poll_at,
            "lastError": st.last_error,
            "messagesHandled": st.messages_handled,
            "repliesSent": st.replies_sent,
        }

    async def start(self) -> None:
        cfg = get_wechat_config()
        if not cfg.enabled or not cfg.auto_reply:
            print("[WeChat] 后台轮询未启用（wechat.enabled / autoReply）", flush=True)
            return
        if not self.is_available():
            print("[WeChat] 后台轮询跳过：wechat MCP 未连接", flush=True)
            return
        if self._task and not self._task.done():
            return
        self._state.running = True
        self._task = asyncio.create_task(self._loop(), name="wechat-poller")
        print(
            f"[WeChat] 后台轮询已启动，间隔 {cfg.poll_interval_seconds}s，自动回复已开",
            flush=True,
        )

    async def stop(self) -> None:
        self._state.running = False
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        self._task = None

    async def _loop(self) -> None:
        cfg = get_wechat_config()
        while self._state.running:
            try:
                async with self._lock:
                    await self._poll_once()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("wechat poller loop error")
                self._state.last_error = "轮询异常，见日志"
            await asyncio.sleep(cfg.poll_interval_seconds)

    async def _poll_once(self) -> None:
        cfg = get_wechat_config()
        self._state.last_poll_at = time.time()

        outcome = await mcp_manager.call_tool(
            GET_MESSAGES,
            {"wait": False, "timeout": cfg.poll_timeout_ms},
        )
        text = outcome.text.strip()

        if text.startswith("工具错误:") or text.startswith("调用工具失败:"):
            self._state.last_error = text
            if "Not logged in" in text or "login_qrcode" in text:
                self._state.logged_in = False
            return

        self._state.logged_in = True
        self._state.last_error = None

        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            self._state.last_error = f"无法解析 get_messages 响应: {text[:200]}"
            return

        messages = payload.get("messages") or []
        if not messages:
            return

        for msg in messages:
            if not isinstance(msg, dict):
                continue
            if msg.get("type") != "received":
                continue
            text_body = (msg.get("text") or "").strip()
            from_user = str(msg.get("from_user_id") or "").strip()
            if not from_user or not text_body:
                continue
            if text_body.startswith("[Image]") or text_body.startswith("[Voice]"):
                text_body = f"（对方发了非文字消息：{text_body}）"
            await self._handle_incoming(from_user, text_body)
            self._state.messages_handled += 1

    async def _handle_incoming(self, from_user: str, text: str) -> None:
        cfg = get_wechat_config()
        llm = get_llm_config()
        if not llm.enabled or not llm.is_configured:
            logger.warning("wechat auto-reply skipped: LLM not configured")
            return

        await self._try_typing(from_user, "typing")

        user_line = f"[微信·{from_user}] {text}"
        try:
            reply, _, _, _ = await _generate_for_user_text(
                user_line,
                persist=True,
                channel_hint=WECHAT_CHANNEL_HINT,
                use_tools=cfg.use_tools_in_reply,
            )
        except Exception as e:
            logger.exception("wechat reply generation failed")
            self._state.last_error = f"生成回复失败: {e}"
            await self._try_typing(from_user, "cancel")
            return

        if not reply.strip():
            await self._try_typing(from_user, "cancel")
            return

        send_out = await mcp_manager.call_tool(
            SEND_TEXT,
            {"to": from_user, "text": reply.strip()},
        )
        if send_out.text.startswith("工具错误:") or send_out.text.startswith("调用工具失败:"):
            self._state.last_error = send_out.text
            logger.warning("wechat send failed: %s", send_out.text)
        else:
            self._state.replies_sent += 1
            schedule_optimize_if_needed()

        await self._try_typing(from_user, "cancel")

    async def _try_typing(self, to_user: str, status: str) -> None:
        outcome = await mcp_manager.call_tool(
            SEND_TYPING,
            {"to": to_user, "status": status},
        )
        if outcome.text.startswith("工具错误:") or outcome.text.startswith("调用工具失败:"):
            logger.debug("wechat typing %s skipped: %s", status, outcome.text)


wechat_poller = WechatPoller()
