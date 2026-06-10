"""感知 builtin 工具：通过桌面桥接主动抓取摄像头。"""

from __future__ import annotations

import json
from typing import Any

from app.domains.perception.service import perception_service
from app.services.builtin_tools.registry import BuiltinToolDef
from app.services.mcp_manager import ToolCallOutcome


async def _capture_camera_frame(args: dict[str, Any]) -> ToolCallOutcome:
    timeout = int(args.get("timeout") or 30)
    result = await perception_service.request_desktop_camera_capture(
        action="capture_camera_frame",
        timeout_seconds=timeout,
    )
    image_url = str(result.get("imageUrl") or "").strip()
    return ToolCallOutcome(
        text=json.dumps(result, ensure_ascii=False),
        image_urls=[image_url] if image_url else [],
    )


async def _describe_camera_scene(args: dict[str, Any]) -> str:
    timeout = int(args.get("timeout") or 30)
    focus = str(args.get("focus") or "").strip()
    result = await perception_service.request_desktop_camera_capture(
        action="describe_camera_scene",
        focus=focus,
        timeout_seconds=timeout,
    )
    return json.dumps(result, ensure_ascii=False)


def get_perception_builtin_tools() -> list[BuiltinToolDef]:
    return [
        BuiltinToolDef(
            name="CaptureCameraFrame",
            description=(
                "通过桌面端抓取当前摄像头单帧，并返回图片 URL。"
                "当你需要主动查看镜头中的当前画面时调用。"
            ),
            parameters={
                "type": "object",
                "properties": {
                    "timeout": {
                        "type": "integer",
                        "description": "等待桌面端返回的超时秒数，默认 30",
                    }
                },
            },
            handler=_capture_camera_frame,
        ),
        BuiltinToolDef(
            name="DescribeCameraScene",
            description=(
                "通过桌面端抓取当前摄像头单帧，再调用视觉模型返回场景描述。"
                "需要助手主动“看一眼镜头”时优先用此工具。"
            ),
            parameters={
                "type": "object",
                "properties": {
                    "focus": {
                        "type": "string",
                        "description": "可选关注点，如“看清桌上的电路板”“判断镜头里的人在做什么”",
                    },
                    "timeout": {
                        "type": "integer",
                        "description": "等待桌面端返回的超时秒数，默认 30",
                    },
                },
            },
            handler=_describe_camera_scene,
        ),
    ]
