"""视觉能力 Provider 抽象（与主 LLM 解耦）。"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class VisionProvider(Protocol):
    async def describe_image(
        self,
        image_bytes: bytes,
        mime_type: str,
        *,
        focus: str = "",
    ) -> str:
        """返回对图片的中文描述。"""

    async def generate_image(
        self,
        prompt: str,
        *,
        aspect_ratio: str = "",
        style: str = "",
    ) -> tuple[bytes, str]:
        """返回 (图片字节, mime_type)。"""
