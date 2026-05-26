"""Google Gemini 视觉理解与生图（AI Studio 免费 API）。"""

from __future__ import annotations

import base64
import logging
from typing import Any

import httpx
from openai import APIError, AsyncOpenAI

from app.config.settings import VisionConfig

logger = logging.getLogger(__name__)


class GeminiVisionProvider:
    def __init__(self, cfg: VisionConfig) -> None:
        self._cfg = cfg
        self._openai = AsyncOpenAI(
            api_key=cfg.api_key,
            base_url=cfg.base_url.rstrip("/") + "/",
            timeout=cfg.timeout_seconds,
        )

    def _describe_instruction(self, focus: str) -> str:
        base = self._cfg.describe_prompt.strip()
        if focus.strip():
            return f"{base}\n\n额外关注点：{focus.strip()}"
        return base

    async def describe_image(
        self,
        image_bytes: bytes,
        mime_type: str,
        *,
        focus: str = "",
    ) -> str:
        b64 = base64.b64encode(image_bytes).decode("ascii")
        data_url = f"data:{mime_type};base64,{b64}"
        try:
            response = await self._openai.chat.completions.create(
                model=self._cfg.understand_model,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": self._describe_instruction(focus)},
                            {
                                "type": "image_url",
                                "image_url": {"url": data_url},
                            },
                        ],
                    }
                ],
                temperature=0.2,
                max_tokens=2048,
            )
        except APIError as e:
            raise RuntimeError(f"Gemini 图像理解失败: {e}") from e

        text = (response.choices[0].message.content or "").strip()
        if not text:
            raise RuntimeError("Gemini 未返回图像描述")
        return text

    async def generate_image(
        self,
        prompt: str,
        *,
        aspect_ratio: str = "",
        style: str = "",
    ) -> tuple[bytes, str]:
        user_text = prompt.strip()
        if not user_text:
            raise ValueError("生图 prompt 不能为空")
        if style.strip():
            user_text = f"{user_text}\n风格要求：{style.strip()}"
        if aspect_ratio.strip():
            user_text = f"{user_text}\n画面比例：{aspect_ratio.strip()}"

        url = (
            f"{self._cfg.native_api_base.rstrip('/')}/models/"
            f"{self._cfg.generate_model}:generateContent"
        )
        body: dict[str, Any] = {
            "contents": [{"parts": [{"text": user_text}]}],
            "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]},
        }

        try:
            async with httpx.AsyncClient(timeout=self._cfg.timeout_seconds) as client:
                resp = await client.post(
                    url,
                    params={"key": self._cfg.api_key},
                    json=body,
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPStatusError as e:
            detail = e.response.text[:500] if e.response is not None else str(e)
            raise RuntimeError(f"Gemini 生图失败 HTTP {e.response.status_code}: {detail}") from e
        except httpx.HTTPError as e:
            raise RuntimeError(f"Gemini 生图请求失败: {e}") from e

        candidates = data.get("candidates") or []
        if not candidates:
            raise RuntimeError(f"Gemini 生图无结果: {data.get('promptFeedback') or data}")

        parts = (candidates[0].get("content") or {}).get("parts") or []
        for part in parts:
            inline = part.get("inlineData") or part.get("inline_data")
            if not inline:
                continue
            raw_b64 = inline.get("data")
            if not raw_b64:
                continue
            mime = inline.get("mimeType") or inline.get("mime_type") or "image/png"
            return base64.b64decode(raw_b64), mime

        text_parts = [p.get("text", "") for p in parts if p.get("text")]
        hint = "\n".join(text_parts).strip()
        raise RuntimeError(
            hint or "Gemini 未返回图片数据（请确认 generateModel 支持 IMAGE 输出）"
        )
