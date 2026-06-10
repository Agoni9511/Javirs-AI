from __future__ import annotations

from app.domains.conversation.context_builder import default_context_builder

def build_system_prompt(
    extra_suffix: str = "",
    user_intent: str = "",
    *,
    preselected_episodes=None,
) -> str:
    return default_context_builder.build_system_prompt(
        extra_suffix,
        user_intent,
        preselected_episodes=preselected_episodes,
    )


def get_recent_chat_turns() -> list[dict[str, str]]:
    return default_context_builder.get_recent_chat_turns()
