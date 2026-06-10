import tempfile
import unittest
from pathlib import Path
import sys
import types

openai_stub = types.ModuleType("openai")


class _FakeApiError(Exception):
    pass


class _FakeOpenAI:
    def __init__(self, *args, **kwargs) -> None:
        pass


class _FakeAsyncOpenAI:
    def __init__(self, *args, **kwargs) -> None:
        pass


openai_stub.APIError = _FakeApiError
openai_stub.OpenAI = _FakeOpenAI
openai_stub.AsyncOpenAI = _FakeAsyncOpenAI
sys.modules.setdefault("openai", openai_stub)

from app.domains.conversation.context_builder import ConversationContextBuilder
from app.domains.conversation import service as conversation_service
from app.domains.tasks.runner import schedule_task
from app.infrastructure.persistence.json.chat_history_repository import JsonChatHistoryRepository
from app.services import memory as memory_exports


class BackendRefactorFullStructureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.history_path = Path(self.temp_dir.name) / "chat-history.json"
        self.repository = JsonChatHistoryRepository(self.history_path)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_memory_package_still_exports_chat_history_store(self) -> None:
        self.assertTrue(hasattr(memory_exports, "chat_history_store"))

    def test_context_builder_uses_repository_recent_turns(self) -> None:
        self.repository.append_user("first")
        self.repository.append_assistant("reply-first")
        self.repository.append_user("pending")

        builder = ConversationContextBuilder(self.repository)
        turns = builder.get_recent_chat_turns(10, include_latest_pending=False)

        self.assertEqual(
            turns,
            [
                {"role": "user", "content": "first"},
                {"role": "assistant", "content": "reply-first"},
            ],
        )

    def test_task_domain_runner_is_the_only_schedule_task_entry(self) -> None:
        source = Path("app/routers/tasks.py").read_text(encoding="utf-8")
        self.assertIn("from app.domains.tasks.runner import schedule_task", source)

    def test_legacy_chat_module_uses_conversation_domain_service(self) -> None:
        source = Path("app/routers/chat.py").read_text(encoding="utf-8")
        self.assertIn("from app.domains.conversation import service as chat_service", source)

    def test_tasks_router_uses_task_domain_runner_directly(self) -> None:
        source = Path("app/routers/tasks.py").read_text(encoding="utf-8")
        self.assertIn("from app.domains.tasks.runner import schedule_task", source)

    def test_legacy_chat_and_task_runner_wrappers_are_removed(self) -> None:
        self.assertFalse(Path("app/services/chat.py").exists())
        self.assertFalse(Path("app/services/task/task_runner.py").exists())


if __name__ == "__main__":
    unittest.main()
