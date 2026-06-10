from __future__ import annotations

from app.config.settings import MemoryConfig, get_llm_config, get_prompts_config, get_settings
from app.domains.perception.service import perception_service
from app.infrastructure.persistence.json.chat_history_repository import chat_history_store
from app.services.memory.episodic_models import EpisodicEpisode
from app.services.memory.episodic_selector import select_episodes
from app.services.memory.memory_selector import select_memories
from app.services.memory.memory_store import memory_store


class ConversationContextBuilder:
    def __init__(
        self,
        history_repository=chat_history_store,
        long_term_memory_store=memory_store,
        *,
        perception_service=perception_service,
    ) -> None:
        self._history_repository = history_repository
        self._memory_store = long_term_memory_store
        self._perception_service = perception_service

    def build_system_prompt(
        self,
        extra_suffix: str = "",
        user_intent: str = "",
        *,
        preselected_episodes: list[EpisodicEpisode] | None = None,
    ) -> str:
        cfg = get_llm_config()
        mem_cfg: MemoryConfig = get_settings().memory
        base = cfg.system_prompt.strip()
        current_round = self._history_repository.current_round()

        user_entries = select_memories(
            self._memory_store.active_entries("user"),
            current_round,
            mem_cfg.user_inject_max_entries,
            mem_cfg.user_inject_max_chars,
        )
        ai_entries = select_memories(
            self._memory_store.active_entries("assistant"),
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
        perception_block = self._perception_service.build_recent_context_block()
        if perception_block:
            parts.append(perception_block)
        if extra_suffix.strip():
            parts.append(extra_suffix.strip())
        return "\n\n".join(parts)

    def get_recent_chat_turns(
        self,
        recent_rounds: int | None = None,
        *,
        include_latest_pending: bool = True,
    ) -> list[dict[str, str]]:
        mem_cfg = get_settings().memory
        rounds = mem_cfg.recent_rounds if recent_rounds is None else recent_rounds
        return [
            {"role": role, "content": content}
            for role, content in self._history_repository.get_recent_turns(
                rounds,
                include_latest_pending=include_latest_pending,
            )
        ]


default_context_builder = ConversationContextBuilder()
