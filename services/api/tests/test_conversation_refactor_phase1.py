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

from app.domains.conversation.history import ConversationHistoryService
from app.infrastructure.persistence.json.chat_history_repository import (
    JsonChatHistoryRepository,
)


class ConversationRefactorPhase1Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.history_path = Path(self.temp_dir.name) / "chat-history.json"
        self.repository = JsonChatHistoryRepository(self.history_path)
        self.service = ConversationHistoryService(self.repository)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_repository_keeps_latest_pending_turn_only(self) -> None:
        self.repository.append_user("first")
        self.repository.append_assistant("reply-first")
        self.repository.append_user("stale-pending")
        self.repository.append_user("latest-pending")

        turns = self.repository.get_recent_turns(10, include_latest_pending=True)

        self.assertEqual(
            turns,
            [
                ("user", "first"),
                ("assistant", "reply-first"),
                ("user", "latest-pending"),
            ],
        )

    def test_history_service_abort_preserves_pending_turn(self) -> None:
        self.repository.append_user("pending only")

        data = self.service.abort_pending_turn()

        self.assertEqual(data["messages"], self.service.get_history_for_ui()["messages"])
        self.assertEqual(len(data["messages"]), 1)
        self.assertEqual(data["messages"][0]["role"], "user")
        self.assertEqual(data["messages"][0]["content"], "pending only")


if __name__ == "__main__":
    unittest.main()
