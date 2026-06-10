from __future__ import annotations

import asyncio
import logging

from app.config.settings import get_llm_config, get_mcp_config, get_task_config
from app.config.settings import get_prompts_config
from app.domains.conversation.context_builder import default_context_builder
from app.domains.conversation.service import _generate_for_user_text
from app.infrastructure.persistence.json.chat_history_repository import chat_history_store
from app.services.agent import run_with_tools
from app.services.memory.memory_optimizer import schedule_optimize_if_needed
from app.services.memory.episodic_selector import select_episodes
from app.services.memory.episodic_store import episodic_store
from app.services.reply_format import normalize_assistant_reply
from app.services.task.task_store import TaskCancelledError, task_store
from app.observability.trace import request_trace, span

logger = logging.getLogger(__name__)


async def _run_task_job(
    task_id: str,
    prompt: str,
    thinking_enabled: bool | None,
) -> None:
    if task_store.is_cancelled(task_id):
        return
    task_store.set_status(task_id, "running")
    step_id: str | None = None

    async def on_tool_start(tool_name: str, arguments: dict) -> None:
        nonlocal step_id
        task_store.abort_if_cancelled(task_id)
        args_preview = ", ".join(f"{k}={v!r}" for k, v in list(arguments.items())[:3])
        step = task_store.append_step(
            task_id,
            f"调用 {tool_name}",
            detail=args_preview or "…",
            status="running",
            tool=tool_name,
        )
        step_id = step.id

    async def on_tool_end(tool_name: str, ok: bool, preview: str) -> None:
        nonlocal step_id
        if step_id:
            task_store.update_step(
                task_id,
                step_id,
                status="done" if ok else "error",
                detail=preview[:500] or ("成功" if ok else "失败"),
            )
            step_id = None
        else:
            task_store.append_step(
                task_id,
                f"调用 {tool_name}",
                detail=preview[:500],
                status="done" if ok else "error",
                tool=tool_name,
            )

    try:
        async with request_trace("task", prompt[:200]):
            task_cfg = get_task_config()
            mcp_cfg = get_mcp_config()
            cfg = get_llm_config()

            if not cfg.enabled or not cfg.is_configured:
                task_store.set_status(task_id, "failed", error="LLM 未配置或未启用")
                return

            async with span("task.prepare", "任务准备"):
                episodes = select_episodes(prompt)
                episode_ids = [e.id for e in episodes]
                if episode_ids:
                    episodic_store.record_usage(episode_ids)

                prompts = get_prompts_config()
                system = default_context_builder.build_system_prompt(
                    prompts.task_mode.strip() + "\n\n" + prompts.mcp_tools.strip(),
                    user_intent=prompt,
                    preselected_episodes=episodes,
                )
                user_line = f"[任务] {prompt}"

            if mcp_cfg.enabled:
                chat_history_store.append_user(
                    user_line,
                    task_id=task_id,
                    episode_ids=episode_ids,
                )
                turns = default_context_builder.get_recent_chat_turns()

                async with span("agent.run", "Agent 工具推理", model=cfg.model):
                    reply, used_tools, images, thinking = await run_with_tools(
                        turns,
                        cfg,
                        system_prompt=system,
                        thinking_enabled=thinking_enabled,
                        max_tool_rounds=task_cfg.max_tool_rounds,
                        on_tool_start=on_tool_start,
                        on_tool_end=on_tool_end,
                        should_cancel=lambda: task_store.is_cancelled(task_id),
                    )
                if task_store.is_cancelled(task_id):
                    return
                chat_history_store.append_assistant(
                    normalize_assistant_reply(reply),
                    images,
                    task_id=task_id,
                )
                if used_tools:
                    schedule_optimize_if_needed()
            else:
                reply, _, images, thinking = await _generate_for_user_text(
                    user_line,
                    persist=True,
                    channel_hint=prompts.task_mode,
                    thinking_enabled=thinking_enabled,
                )

            if task_store.is_cancelled(task_id):
                return

            task_store.complete(task_id, reply, images, thinking)
            finished = task_store.get(task_id)
            if finished:
                if episode_ids and finished.status == "completed":
                    episodic_store.record_usage(
                        episode_ids,
                        success=True,
                        increment_use=False,
                    )
                from app.services.memory.episodic_reflector import schedule_episode_reflect

                schedule_episode_reflect(finished)
    except TaskCancelledError:
        if not task_store.is_cancelled(task_id):
            task_store.mark_cancelled(task_id)
    except asyncio.CancelledError:
        if task_store.is_cancelled(task_id):
            return
        raise
    except Exception as e:
        if task_store.is_cancelled(task_id):
            return
        logger.exception("task %s failed", task_id)
        task_store.set_status(task_id, "failed", error=str(e))
        task_store.append_step(task_id, "任务失败", detail=str(e), status="error")
        failed = task_store.get(task_id)
        if failed:
            from app.services.memory.episodic_reflector import schedule_episode_reflect

            schedule_episode_reflect(failed)
    finally:
        task_store.clear_running_job(task_id)


def schedule_task(task_id: str, prompt: str, thinking_enabled: bool | None = None) -> None:
    job = asyncio.create_task(_run_task_job(task_id, prompt, thinking_enabled))
    task_store.register_running_job(task_id, job)
