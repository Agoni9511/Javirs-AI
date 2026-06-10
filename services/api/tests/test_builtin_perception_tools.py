import asyncio
import json
import sys
import types
import unittest
from unittest import mock

openai_stub = types.ModuleType("openai")


class _FakeApiError(Exception):
    pass


class _FakeAsyncOpenAI:
    def __init__(self, *args, **kwargs) -> None:
        pass


openai_stub.APIError = _FakeApiError
openai_stub.AsyncOpenAI = _FakeAsyncOpenAI
sys.modules.setdefault("openai", openai_stub)

from app.services.builtin_tools.perception import _capture_camera_frame
from app.services.mcp_manager import ToolCallOutcome


class BuiltinPerceptionToolsTests(unittest.TestCase):
    def test_capture_camera_frame_exposes_image_url_in_tool_outcome(self) -> None:
        async def scenario() -> None:
            with mock.patch(
                "app.services.builtin_tools.perception.perception_service.request_desktop_camera_capture",
                new=mock.AsyncMock(
                    return_value={
                        "status": "ok",
                        "action": "capture_camera_frame",
                        "imageUrl": "/api/media/camera.png",
                    }
                ),
            ) as request_mock:
                outcome = await _capture_camera_frame({"timeout": 12})

            request_mock.assert_awaited_once_with(
                action="capture_camera_frame",
                timeout_seconds=12,
            )
            self.assertIsInstance(outcome, ToolCallOutcome)
            self.assertEqual(outcome.image_urls, ["/api/media/camera.png"])
            self.assertEqual(
                json.loads(outcome.text),
                {
                    "status": "ok",
                    "action": "capture_camera_frame",
                    "imageUrl": "/api/media/camera.png",
                },
            )

        asyncio.run(scenario())


if __name__ == "__main__":
    unittest.main()
