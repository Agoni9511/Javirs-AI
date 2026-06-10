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

from app.domains.perception.service import PerceptionService
from app.infrastructure.persistence.json.perception_event_repository import (
    JsonPerceptionEventRepository,
)
from app.infrastructure.persistence.json.perception_runtime_repository import (
    JsonPerceptionRuntimeRepository,
)
from app.domains.conversation.context_builder import ConversationContextBuilder


class PerceptionPhase1Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.events_path = Path(self.temp_dir.name) / "perception-events.json"
        self.runtime_path = Path(self.temp_dir.name) / "perception-runtime.json"
        self.repository = JsonPerceptionEventRepository(self.events_path)
        self.runtime_repository = JsonPerceptionRuntimeRepository(self.runtime_path)
        self.service = PerceptionService(self.repository, self.runtime_repository)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_ingest_event_and_status_summary(self) -> None:
        event = self.service.ingest_event(
            source="camera",
            kind="image",
            summary="看到了桌面上的安装向导",
            text="界面包含下一步按钮和许可协议复选框",
        )

        status = self.service.get_status()

        self.assertEqual(event.source, "camera")
        self.assertEqual(status["totalRecentEvents"], 1)
        self.assertEqual(status["sources"][0]["id"], "camera")

    def test_context_builder_includes_recent_perception_summary(self) -> None:
        self.service.ingest_event(
            source="system_audio",
            kind="speech",
            summary="系统扬声器里有人提到会议十分钟后开始",
            text="会议十分钟后开始，请准备",
        )

        builder = ConversationContextBuilder(
            perception_service=self.service,
        )
        prompt = builder.build_system_prompt()

        self.assertNotIn("最近环境感知", prompt)

        self.service.update_runtime(
            mode="realtime",
            auto_inject=True,
            channels={"screen": True, "camera": False, "microphone": False, "system_audio": True},
        )
        prompt = builder.build_system_prompt()

        self.assertIn("最近环境感知", prompt)
        self.assertIn("会议十分钟后开始", prompt)

    def test_describe_and_ingest_visual_event_uses_descriptor_text(self) -> None:
        event = self.service.describe_and_ingest_visual_event(
            source="screen",
            raw_ref="/api/media/sample.png",
            focus="读出界面中的主要按钮",
            describe_func=lambda ref, *, focus="": "画面中有“下一步”和“取消”两个按钮",
        )

        self.assertEqual(event.rawRef, "/api/media/sample.png")
        self.assertIn("下一步", event.summary)
        self.assertIn("取消", event.text)

    def test_runtime_updates_are_reflected_in_status(self) -> None:
        runtime = self.service.update_runtime(
            mode="assist",
            auto_inject=True,
            channels={"screen": True, "camera": True, "microphone": False, "system_audio": False},
        )
        status = self.service.get_status()

        self.assertEqual(runtime.mode, "assist")
        self.assertTrue(status["runtime"]["autoInject"])
        self.assertTrue(status["runtime"]["channels"]["camera"])

    def test_desktop_bridge_request_lifecycle(self) -> None:
        async def scenario() -> None:
            task = asyncio.create_task(
                self.service.request_desktop_camera_capture(
                    action="capture_camera_frame",
                    timeout_seconds=5,
                )
            )
            await asyncio.sleep(0)
            request = self.service.claim_next_desktop_request()
            self.assertIsNotNone(request)
            self.assertEqual(request.action, "capture_camera_frame")

            result = await self.service.complete_desktop_request(
                request.id,
                raw_ref="/api/media/camera.png",
            )
            self.assertEqual(result["status"], "ok")
            awaited = await task
            self.assertEqual(awaited["imageUrl"], "/api/media/camera.png")

        import asyncio

        asyncio.run(scenario())


if __name__ == "__main__":
    unittest.main()
