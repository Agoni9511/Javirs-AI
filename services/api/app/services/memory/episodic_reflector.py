from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal

from openai import APIError

from app.config.settings import get_llm_config, get_memory_config
from app.services.llm import _client
from app.services.memory.episodic_models import EpisodicEpisode
from app.services.memory.episodic_selector import find_similar_for_reflect
from app.services.memory.episodic_store import episodic_store
from app.services.memory.episodic_trace import ToolTraceCollector, TraceStep
from app.services.memory.memory_store import chat_history_store

if TYPE_CHECKING:
    from app.services.task.models import TaskRecord

logger = logging.getLogger(__name__)

ReflectStatus = Literal["completed", "failed"]

REFLECTOR_PROMPT = """你是贾维斯操作经验整理器。根据一次任务或对话的工具调用轨迹，更新「情景操作经验」JSON。

规则：
1. 只输出 JSON，不要 markdown。
2. 先对照「已有相似经验」：若已有条目可覆盖本次教训，action=reuse；若需补充新场景，action=upsert；若过于简单或无新教训，action=skip。
3. category 只能是：daily_ops, file_open, app_launch, terminal, window_ui, filesystem, wechat, misc。
4. entry 字段：title（短标题）, summary（1-3 句）, reuseHint（何时复用）, recommended（字符串数组）, antiPatterns（字符串数组）, tags（关键词数组）。
5. 重点沉淀：工具选错、PATH/路径问题、应先 Snapshot 再操作、成功路径。
6. 不要写入密码、API Key；路径中的用户名可泛化为「用户目录」。
7. reuse 时填 reuseEpisodeId（必须是已有经验 id）；upsert 时不要填 id（系统生成）。

输出格式：
{"action":"reuse|upsert|skip","reuseEpisodeId":"...","entry":{"category":"file_open","title":"...","summary":"...","reuseHint":"...","recommended":["..."],"antiPatterns":["..."],"tags":["..."]}}
"""


@dataclass
class ReflectSource:
    prompt: str
    status: ReflectStatus
    steps: list[TraceStep]
    chat_rounds: list[int]
    chat_message_ids: list[str]
    task_id: str | None = None
    error: str | None = None


def _format_trace_steps(steps: list[TraceStep]) -> str:
    lines: list[str] = []
    for step in steps:
        flag = "OK" if step.status == "done" else step.status.upper()
        tool = f" [{step.tool}]" if step.tool else ""
        lines.append(f"- [{flag}]{tool} {step.label}: {step.detail[:300]}")
    return "\n".join(lines) or "（无步骤）"


def _format_existing(episodes: list[EpisodicEpisode]) -> str:
    if not episodes:
        return "（无相似经验）"
    parts: list[str] = []
    for e in episodes:
        parts.append(
            f"id={e.id} [{e.category}] {e.title}\n  {e.summary}\n  适用：{e.reuse_hint}"
        )
    return "\n\n".join(parts)


def _chat_refs_for_task(task_id: str) -> tuple[list[int], list[str]]:
    data = chat_history_store.load()
    rounds: list[int] = []
    message_ids: list[str] = []
    for msg in data.messages:
        if msg.task_id == task_id:
            rounds.append(msg.round)
            message_ids.append(msg.id)
    return sorted(set(rounds)), message_ids


def _parse_reflect_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(lines[1:-1] if len(lines) > 2 else lines)
    return json.loads(text)


def _apply_reflect_result(payload: dict[str, Any], source: ReflectSource) -> None:
    action = str(payload.get("action", "skip")).lower()
    if action == "skip":
        return

    now = int(time.time() * 1000)
    cfg = get_memory_config()

    if action == "reuse":
        episode_id = str(payload.get("reuseEpisodeId") or "").strip()
        if not episode_id:
            return
        existing = episodic_store.get(episode_id)
        if not existing or existing.status != "active":
            return
        episodic_store.merge_source_refs(
            episode_id,
            task_id=source.task_id,
            chat_rounds=source.chat_rounds,
            chat_message_ids=source.chat_message_ids,
        )
        existing = episodic_store.get(episode_id)
        if not existing:
            return
        existing.updated_at = now
        if source.status == "completed":
            existing.success_count += 1
        raw_entry = payload.get("entry") or {}
        summary = str(raw_entry.get("summary", "")).strip()
        if summary and summary not in existing.summary:
            existing.summary = (existing.summary + " " + summary).strip()[:600]
        episodic_store.upsert(existing)
        logger.info("episodic reuse %s", episode_id)
        return

    if action != "upsert":
        return

    raw = payload.get("entry") or {}
    title = str(raw.get("title", "")).strip()
    summary = str(raw.get("summary", "")).strip()
    if not title or not summary:
        return

    category = str(raw.get("category", "misc"))
    if category not in (
        "daily_ops",
        "file_open",
        "app_launch",
        "terminal",
        "window_ui",
        "filesystem",
        "wechat",
        "misc",
    ):
        category = "misc"

    entry = EpisodicEpisode(
        id=str(uuid.uuid4()),
        category=category,  # type: ignore[arg-type]
        title=title[:120],
        summary=summary[:600],
        reuseHint=str(raw.get("reuseHint", "")).strip()[:200],
        recommended=[str(x).strip() for x in raw.get("recommended", []) if str(x).strip()][:6],
        antiPatterns=[str(x).strip() for x in raw.get("antiPatterns", []) if str(x).strip()][:6],
        tags=[str(x).strip() for x in raw.get("tags", []) if str(x).strip()][:12],
        status="active",
        useCount=0,
        successCount=1 if source.status == "completed" else 0,
        sourceTaskId=source.task_id,
        sourceChatRounds=source.chat_rounds,
        sourceChatMessageIds=source.chat_message_ids,
        createdAt=now,
        updatedAt=now,
    )
    episodic_store.upsert(entry)
    episodic_store.prune_active(cfg.episodic_store_max_entries)
    logger.info("episodic upsert %s", entry.id)


def _should_reflect(source: ReflectSource, *, for_chat: bool) -> bool:
    cfg = get_memory_config()
    if not cfg.episodic_enabled:
        return False
    if for_chat:
        if not cfg.episodic_reflect_on_chat_complete:
            return False
    elif not cfg.episodic_reflect_on_task_complete:
        return False

    tool_steps = [s for s in source.steps if s.tool or s.status == "error"]
    if len(tool_steps) < cfg.episodic_reflect_min_steps and source.status == "completed":
        return False
    return True


async def run_reflect(source: ReflectSource, *, for_chat: bool = False) -> None:
    if not _should_reflect(source, for_chat=for_chat):
        return

    llm = get_llm_config()
    if not llm.enabled or not llm.is_configured:
        return

    similar = find_similar_for_reflect(source.prompt)
    kind = "对话" if for_chat else "任务"

    user_prompt = (
        f"{kind}：{source.prompt}\n"
        f"结果：{source.status}\n"
        f"错误：{source.error or '无'}\n\n"
        f"工具轨迹：\n{_format_trace_steps(source.steps)}\n\n"
        f"已有相似经验：\n{_format_existing(similar)}\n\n"
        f"来源 chat-history 轮次：{source.chat_rounds}\n"
        f"来源消息 id：{source.chat_message_ids}"
    )

    client = _client(llm)
    try:
        response = await asyncio.to_thread(
            client.chat.completions.create,
            model=llm.model,
            messages=[
                {"role": "system", "content": REFLECTOR_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
            max_tokens=1200,
        )
    except APIError as e:
        logger.warning("episodic reflector LLM failed: %s", e)
        return

    text = (response.choices[0].message.content or "").strip()
    if not text:
        return

    try:
        payload = _parse_reflect_json(text)
        _apply_reflect_result(payload, source)
    except (json.JSONDecodeError, TypeError, ValueError) as e:
        logger.warning("episodic reflector parse failed: %s", e)


def _schedule_reflect(source: ReflectSource, *, for_chat: bool) -> None:
    async def _job() -> None:
        try:
            await run_reflect(source, for_chat=for_chat)
        except Exception:
            logger.exception("episodic reflect failed")

    asyncio.create_task(_job())


async def run_episode_reflect(task: TaskRecord) -> None:
    chat_rounds, chat_message_ids = _chat_refs_for_task(task.id)
    source = ReflectSource(
        prompt=task.prompt,
        status="failed" if task.status == "failed" else "completed",
        steps=[
            TraceStep(
                label=step.label,
                detail=step.detail,
                status="error" if step.status == "error" else "done",
                tool=step.tool,
                step_id=step.id,
            )
            for step in task.steps
        ],
        chat_rounds=chat_rounds,
        chat_message_ids=chat_message_ids,
        task_id=task.id,
        error=task.error,
    )
    await run_reflect(source, for_chat=False)


def schedule_episode_reflect(task: TaskRecord) -> None:
    chat_rounds, chat_message_ids = _chat_refs_for_task(task.id)
    source = ReflectSource(
        prompt=task.prompt,
        status="failed" if task.status == "failed" else "completed",
        steps=[
            TraceStep(
                label=step.label,
                detail=step.detail,
                status="error" if step.status == "error" else "done",
                tool=step.tool,
                step_id=step.id,
            )
            for step in task.steps
        ],
        chat_rounds=chat_rounds,
        chat_message_ids=chat_message_ids,
        task_id=task.id,
        error=task.error,
    )
    _schedule_reflect(source, for_chat=False)


def schedule_chat_episode_reflect(
    prompt: str,
    collector: ToolTraceCollector,
    *,
    chat_rounds: list[int],
    chat_message_ids: list[str],
    success: bool = True,
    error: str | None = None,
) -> None:
    source = ReflectSource(
        prompt=prompt,
        status="completed" if success else "failed",
        steps=list(collector.steps),
        chat_rounds=chat_rounds,
        chat_message_ids=chat_message_ids,
        task_id=None,
        error=error,
    )
    _schedule_reflect(source, for_chat=True)
