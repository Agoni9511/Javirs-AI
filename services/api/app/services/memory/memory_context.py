from __future__ import annotations

from app.config.settings import MemoryConfig, get_llm_config, get_prompts_config, get_settings
from app.services.memory.episodic_models import EpisodicEpisode
from app.services.memory.episodic_selector import select_episodes
from app.services.memory.memory_selector import select_memories
from app.services.memory.memory_store import chat_history_store, memory_store

def build_system_prompt(
    extra_suffix: str = "",
    user_intent: str = "",
    *,
    preselected_episodes: list[EpisodicEpisode] | None = None,
) -> str:
    cfg = get_llm_config()
    mem_cfg: MemoryConfig = get_settings().memory
    base = cfg.system_prompt.strip()
    current_round = chat_history_store.current_round()

    user_entries = select_memories(
        memory_store.active_entries("user"),
        current_round,
        mem_cfg.user_inject_max_entries,
        mem_cfg.user_inject_max_chars,
    )
    ai_entries = select_memories(
        memory_store.active_entries("assistant"),
        current_round,
        mem_cfg.ai_inject_max_entries,
        mem_cfg.ai_inject_max_chars,
    )

    episodes = preselected_episodes
    if episodes is None and user_intent.strip() and mem_cfg.episodic_enabled:
        episodes = select_episodes(user_intent)

    prompts = get_prompts_config()
    parts = [base, prompts.reply_style.strip()]
    if user_entries:
        lines = [f"- [{e.category}] {e.content}" for e in user_entries]
        parts.append("【用户长期记忆】\n" + "\n".join(lines))
    if ai_entries:
        lines = [f"- [{e.category}] {e.content}" for e in ai_entries]
        parts.append("【助手行为记忆】\n" + "\n".join(lines))
    if episodes:
        lines = [f"- {e.inject_text()}" for e in episodes]
        parts.append("【操作经验—同类任务可参考】\n" + "\n\n".join(lines))
        parts.append(prompts.episodic_hint.strip())
    if user_entries or ai_entries:
        parts.append(prompts.memory_conflict_hint.strip())
    if extra_suffix.strip():
        parts.append(extra_suffix.strip())
    return "\n\n".join(parts)


def get_recent_chat_turns() -> list[dict[str, str]]:
    mem_cfg = get_settings().memory
    return [
        {"role": role, "content": content}
        for role, content in chat_history_store.get_recent_turns(mem_cfg.recent_rounds)
    ]
