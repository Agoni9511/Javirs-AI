from __future__ import annotations

from app.config.settings import MemoryConfig, get_llm_config, get_settings
from app.services.memory.episodic_models import EpisodicEpisode
from app.services.memory.episodic_selector import select_episodes
from app.services.memory.memory_selector import select_memories
from app.services.memory.memory_store import chat_history_store, memory_store

MEMORY_CONFLICT_HINT = """
记忆使用说明：
- 下方「用户长期记忆」「助手行为记忆」为摘要，可能与最近对话细节冲突。
- 若冲突，以最近对话为准；习惯类与临时事件可并存（例如长期喜甜、近期想换口味）。
- 不要复述记忆原文，自然融入回答即可。
"""

EPISODIC_HINT = """
操作经验使用说明：
- 下方「操作经验」来自历史任务的工具试错总结；仅在同类型任务时参考。
- 若与当前环境或用户最新指令冲突，以当前指令和工具返回为准。
- 可复用推荐路径，避免重复 antiPatterns 中的做法。
"""

REPLY_STYLE = """
【回复风格—必须遵守】
- 语气沉稳、干练，友好但不油；像可靠的本机助手，不要卖萌、捧哏或表演式热情。
- 禁止使用 Markdown（不要用 **加粗**、# 标题、- 或 * 列表等）；前端只显示纯文本。
- 不要滥用 emoji；多数回复完全不用，必要时整条最多一个。
- 避免空洞套话：「到！」「好嘞！」「洗耳恭听」「随叫随到」「有何吩咐」「随时待命」等。
- 直接回答问题；需要分点时用短段落，不要用 bullet 符号。
- 若已知用户姓名可直接称呼；不要称「主人」。
"""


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

    parts = [base, REPLY_STYLE.strip()]
    if user_entries:
        lines = [f"- [{e.category}] {e.content}" for e in user_entries]
        parts.append("【用户长期记忆】\n" + "\n".join(lines))
    if ai_entries:
        lines = [f"- [{e.category}] {e.content}" for e in ai_entries]
        parts.append("【助手行为记忆】\n" + "\n".join(lines))
    if episodes:
        lines = [f"- {e.inject_text()}" for e in episodes]
        parts.append("【操作经验—同类任务可参考】\n" + "\n\n".join(lines))
        parts.append(EPISODIC_HINT.strip())
    if user_entries or ai_entries:
        parts.append(MEMORY_CONFLICT_HINT.strip())
    if extra_suffix.strip():
        parts.append(extra_suffix.strip())
    return "\n\n".join(parts)


def get_recent_chat_turns() -> list[dict[str, str]]:
    mem_cfg = get_settings().memory
    return [
        {"role": role, "content": content}
        for role, content in chat_history_store.get_recent_turns(mem_cfg.recent_rounds)
    ]
