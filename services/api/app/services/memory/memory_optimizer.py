from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from typing import Any

from openai import APIError

from app.config.settings import MemoryConfig, get_llm_config, get_settings
from app.services.llm import _client
from app.services.memory.memory_guard import is_sensitive, sanitize_entry
from app.services.memory.memory_store import chat_history_store, memory_store
from app.services.memory.models import MemoryEntry

logger = logging.getLogger(__name__)

OPTIMIZER_PROMPT = """你是贾维斯记忆整理器。根据最近对话片段，更新长期记忆 JSON。

规则：
1. 只输出 JSON 对象，不要 markdown。
2. 禁止写入密码、API Key、身份证等敏感信息。
3. 用户记忆 scope=user；助手 persona/风格 scope=assistant。
4. category 只能是：identity, habit, preference, event_recent, event_old, context, style, capability, boundary。
5. priority 数字越小越重要；你会给出建议值，系统会按 category 再 clamp。
6. 习惯与临时事件可并存；旧事件可 archive。
7. 助手 style 记忆应描述「简洁、无 Markdown/emoji」等，不要保存卖萌、表演式语气。
8. ops 数组，每项为 {"action":"upsert"|"archive","scope":"user"|"assistant","entry":{...}}。
9. upsert 的 entry 需含 content, category, priority；可选 habitStrength(0-1), sourceRounds。
10. archive 的 entry 只需 id。

输出格式：
{"ops":[{"action":"upsert","scope":"user","entry":{"content":"...","category":"habit","priority":15,"habitStrength":0.8,"sourceRounds":[18,19,20]}}]}
"""


def _round_messages(start: int, end: int) -> str:
    data = chat_history_store.load()
    lines: list[str] = []
    for msg in data.messages:
        if start <= msg.round <= end:
            prefix = "用户" if msg.role == "user" else "助手"
            lines.append(f"[R{msg.round}] {prefix}: {msg.content}")
    return "\n".join(lines) or "（无消息）"


def _existing_summary() -> str:
    user = memory_store.load_user()
    ai = memory_store.load_ai()
    parts: list[str] = []
    for e in user.entries:
        if e.status == "active":
            parts.append(f"user/{e.id}: [{e.category}] {e.content}")
    for e in ai.entries:
        if e.status == "active":
            parts.append(f"assistant/{e.id}: [{e.category}] {e.content}")
    return "\n".join(parts) or "（空）"


def _apply_ops(ops: list[dict[str, Any]], round_end: int) -> None:
    mem_cfg: MemoryConfig = get_settings().memory
    now = int(time.time() * 1000)

    for op in ops:
        action = op.get("action")
        scope = op.get("scope")
        if scope not in ("user", "assistant"):
            continue
        if action == "archive":
            entry_id = (op.get("entry") or {}).get("id")
            if entry_id:
                memory_store.archive_entry(scope, str(entry_id))
            continue
        if action != "upsert":
            continue

        raw = op.get("entry") or {}
        content = str(raw.get("content", "")).strip()
        if not content or is_sensitive(content):
            continue

        entry_id = str(raw.get("id") or uuid.uuid4())
        category = raw.get("category", "context")
        if category not in (
            "identity",
            "habit",
            "preference",
            "event_recent",
            "event_old",
            "context",
            "style",
            "capability",
            "boundary",
        ):
            category = "context"

        entry = MemoryEntry(
            id=entry_id,
            scope=scope,
            content=content,
            category=category,
            priority=int(raw.get("priority", 50)),
            status="active",
            habitStrength=raw.get("habitStrength"),
            sourceRounds=[int(x) for x in raw.get("sourceRounds", []) if isinstance(x, (int, float))],
            createdAt=now,
            updatedAt=now,
            lastMentionedRound=round_end,
        )
        sanitized = sanitize_entry(entry)
        if sanitized:
            memory_store.upsert_entry(scope, sanitized)

    for scope, max_entries in (("user", mem_cfg.user_store_max_entries), ("assistant", mem_cfg.ai_store_max_entries)):
        data = memory_store.load_user() if scope == "user" else memory_store.load_ai()
        active = [e for e in data.entries if e.status == "active"]
        if len(active) <= max_entries:
            continue
        active.sort(key=lambda e: e.priority, reverse=True)
        keep = {e.id for e in active[:max_entries]}
        for e in data.entries:
            if e.status == "active" and e.id not in keep:
                e.status = "archived"
        data.last_optimized_round = round_end
        if scope == "user":
            memory_store.save_user(data)
        else:
            memory_store.save_ai(data)


def _parse_optimizer_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(lines[1:-1] if len(lines) > 2 else lines)
    return json.loads(text)


async def run_optimizer(round_start: int, round_end: int) -> None:
    cfg = get_llm_config()
    if not cfg.enabled or not cfg.is_configured:
        return

    user_prompt = (
        f"整理第 {round_start}–{round_end} 轮对话记忆。\n\n"
        f"现有记忆：\n{_existing_summary()}\n\n"
        f"对话片段：\n{_round_messages(round_start, round_end)}"
    )

    client = _client(cfg)
    try:
        response = await asyncio.to_thread(
            client.chat.completions.create,
            model=cfg.model,
            messages=[
                {"role": "system", "content": OPTIMIZER_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
            max_tokens=2048,
        )
    except APIError as e:
        logger.warning("memory optimizer LLM failed: %s", e)
        return

    text = (response.choices[0].message.content or "").strip()
    if not text:
        return

    try:
        payload = _parse_optimizer_json(text)
        ops = payload.get("ops", [])
        if isinstance(ops, list):
            _apply_ops(ops, round_end)
            user_data = memory_store.load_user()
            ai_data = memory_store.load_ai()
            user_data.last_optimized_round = round_end
            ai_data.last_optimized_round = round_end
            memory_store.save_user(user_data)
            memory_store.save_ai(ai_data)
            logger.info("memory optimized for rounds %s-%s, ops=%s", round_start, round_end, len(ops))
    except (json.JSONDecodeError, TypeError, ValueError) as e:
        logger.warning("memory optimizer parse failed: %s", e)


def schedule_optimize_if_needed() -> bool:
    mem_cfg = get_settings().memory
    total = chat_history_store.total_rounds()
    if total <= 0 or total % mem_cfg.optimize_every_rounds != 0:
        return False

    user_data = memory_store.load_user()
    if user_data.last_optimized_round >= total:
        return False

    round_end = total
    round_start = max(1, round_end - mem_cfg.optimize_every_rounds + 1)

    async def _task() -> None:
        try:
            await run_optimizer(round_start, round_end)
        except Exception:
            logger.exception("memory optimizer task failed")

    asyncio.create_task(_task())
    return True
