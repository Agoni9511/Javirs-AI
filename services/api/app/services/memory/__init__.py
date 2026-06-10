"""本地长期记忆：chat-history / user-memory / ai-memory / episodic-memory。"""


def __getattr__(name: str):
    if name in {"ChatHistoryStore", "chat_history_store", "memory_store"}:
        from app.services.memory.memory_store import (
            ChatHistoryStore,
            chat_history_store,
            memory_store,
        )

        exports = {
            "ChatHistoryStore": ChatHistoryStore,
            "chat_history_store": chat_history_store,
            "memory_store": memory_store,
        }
        return exports[name]
    raise AttributeError(name)


def build_system_prompt(*args, **kwargs):
    from app.services.memory.memory_context import build_system_prompt as impl

    return impl(*args, **kwargs)


def get_recent_chat_turns(*args, **kwargs):
    from app.services.memory.memory_context import get_recent_chat_turns as impl

    return impl(*args, **kwargs)


def schedule_optimize_if_needed(*args, **kwargs):
    from app.services.memory.memory_optimizer import schedule_optimize_if_needed as impl

    return impl(*args, **kwargs)


__all__ = [
    "ChatHistoryStore",
    "chat_history_store",
    "memory_store",
    "build_system_prompt",
    "get_recent_chat_turns",
    "schedule_optimize_if_needed",
]
