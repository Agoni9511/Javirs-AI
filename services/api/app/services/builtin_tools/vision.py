"""视觉 builtin 工具：由 DeepSeek 决定是否调用 Gemini。"""

from __future__ import annotations

import json
from typing import Any

from app.config.settings import get_vision_config
from app.services.builtin_tools.registry import BuiltinToolDef
from app.services.mcp_manager import ToolCallOutcome
from app.services.vision import (
    VisionNotConfiguredError,
    VisionNotEnabledError,
    describe_image_ref,
    generate_image_from_prompt,
)


async def _describe_image(args: dict[str, Any]) -> str:
    ref = (args.get("imageUrl") or args.get("filename") or "").strip()
    focus = (args.get("focus") or "").strip()
    try:
        description = await describe_image_ref(ref, focus=focus)
    except (VisionNotEnabledError, VisionNotConfiguredError) as e:
        return str(e)
    except Exception as e:
        return f"图像理解失败: {e}"

    return json.dumps(
        {
            "status": "ok",
            "action": "describe_image",
            "imageRef": ref,
            "description": description,
        },
        ensure_ascii=False,
    )


async def _generate_image(args: dict[str, Any]) -> ToolCallOutcome:
    prompt = (args.get("prompt") or "").strip()
    if not prompt:
        return ToolCallOutcome(text="请提供 prompt（要生成的画面描述）")

    try:
        url, note = await generate_image_from_prompt(
            prompt,
            aspect_ratio=str(args.get("aspectRatio") or ""),
            style=str(args.get("style") or ""),
        )
    except (VisionNotEnabledError, VisionNotConfiguredError) as e:
        return ToolCallOutcome(text=str(e))
    except Exception as e:
        return ToolCallOutcome(text=f"图像生成失败: {e}")

    return ToolCallOutcome(
        text=json.dumps(
            {
                "status": "ok",
                "action": "generate_image",
                "message": note,
                "imageUrl": url,
            },
            ensure_ascii=False,
        ),
        image_urls=[url],
    )


def get_vision_builtin_tools() -> list[BuiltinToolDef]:
    if not get_vision_config().enabled:
        return []

    return [
        BuiltinToolDef(
            name="DescribeImage",
            description=(
                "调用视觉模型理解一张图片，返回客观中文描述（界面、文字、按钮等）。"
                "截图工具只负责拿到图；当你需要准确理解画面内容时再调用本工具，"
                "不要凭猜测描述 UI。参数 imageUrl 填 /api/media/xxx.png 或工具返回的 URL。"
            ),
            parameters={
                "type": "object",
                "properties": {
                    "imageUrl": {
                        "type": "string",
                        "description": "图片 URL（如 /api/media/abc.png）或本机路径",
                    },
                    "filename": {
                        "type": "string",
                        "description": "与 imageUrl 二选一：仅文件名 abc.png",
                    },
                    "focus": {
                        "type": "string",
                        "description": "可选：额外关注点，如「读图中文字」「列出可点击按钮」",
                    },
                },
            },
            handler=_describe_image,
        ),
        BuiltinToolDef(
            name="GenerateImage",
            description=(
                "根据文字描述生成图片（设计草图、配图等），结果会显示在聊天窗口。"
                "仅当用户明确需要生成/绘制图片时调用。"
            ),
            parameters={
                "type": "object",
                "properties": {
                    "prompt": {
                        "type": "string",
                        "description": "要生成的画面描述（中文或英文）",
                    },
                    "aspectRatio": {
                        "type": "string",
                        "description": "可选画面比例，如 16:9、1:1",
                    },
                    "style": {
                        "type": "string",
                        "description": "可选风格，如 flat UI、水彩、像素风",
                    },
                },
                "required": ["prompt"],
            },
            handler=_generate_image,
        ),
    ]
