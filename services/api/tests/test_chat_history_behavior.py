import tempfile
import unittest
from pathlib import Path
import sys
import types
from unittest.mock import patch

openai_stub = types.ModuleType("openai")


class _FakeApiError(Exception):
    pass


class _FakeOpenAI:
    def __init__(self, *args, **kwargs) -> None:
        pass


openai_stub.APIError = _FakeApiError
openai_stub.OpenAI = _FakeOpenAI
sys.modules.setdefault("openai", openai_stub)

from app.services.memory.memory_store import ChatHistoryStore


class ChatHistoryBehaviorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.history_path = Path(self.temp_dir.name) / "chat-history.json"
        self.store = ChatHistoryStore()

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_recent_turns_excludes_stale_pending_rounds_but_keeps_latest_pending(self) -> None:
        with patch("app.services.memory.memory_store.CHAT_HISTORY_PATH", self.history_path):
            self.store.append_user("first")
            self.store.append_assistant("reply-first")
            self.store.append_user("stale-pending")
            self.store.append_user("latest-pending")

            turns = self.store.get_recent_turns(10, include_latest_pending=True)

        self.assertEqual(
            turns,
            [
                ("user", "first"),
                ("assistant", "reply-first"),
                ("user", "latest-pending"),
            ],
        )

    def test_recent_turns_can_exclude_latest_pending_round_when_requested(self) -> None:
        with patch("app.services.memory.memory_store.CHAT_HISTORY_PATH", self.history_path):
            self.store.append_user("first")
            self.store.append_assistant("reply-first")
            self.store.append_user("pending only")

            turns = self.store.get_recent_turns(10, include_latest_pending=False)

        self.assertEqual(
            turns,
            [
                ("user", "first"),
                ("assistant", "reply-first"),
            ],
        )


if __name__ == "__main__":
    unittest.main()
