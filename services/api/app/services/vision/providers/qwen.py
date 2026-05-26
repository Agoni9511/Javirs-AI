"""阿里云百炼 / DashScope：通义千问 VL + 万相文生图。"""

from __future__ import annotations

import asyncio
import base64
import logging
import time
from typing import Any

import httpx
from openai import APIError, AsyncOpenAI

from app.config.settings import VisionConfig

logger = logging.getLogger(__name__)

# 万相 size：aspect_ratio 简写 → 百炼 parameters.size
_ASPECT_TO_SIZE: dict[str, str] = {
    "1:1": "1024*1024",
    "16:9": "1280*720",
    "9:16": "720*1280",
    "4:3": "1024*768",
    "3:4": "768*1024",
}


def _uses_qwen_image_api(model: str) -> bool:
    """千问 Qwen-Image 系列走 multimodal-generation，万相 wan* 走 text2image。"""
    name = model.strip().lower()
    return name.startswith("qwen-image") or name.startswith("qwen_image")


class QwenVisionProvider:
    """看图：OpenAI 兼容 chat；生图：Qwen-Image 同步 或 万相异步。"""

    def __init__(self, cfg: VisionConfig) -> None:
        self._cfg = cfg
        self._openai = AsyncOpenAI(
            api_key=cfg.api_key,
            base_url=cfg.base_url.rstrip("/") + "/",
            timeout=cfg.timeout_seconds,
        )
        self._api_root = cfg.native_api_base.rstrip("/")

    def _auth_headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._cfg.api_key}",
            "Content-Type": "application/json",
        }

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
            raise RuntimeError(f"通义千问图像理解失败: {e}") from e

        text = (response.choices[0].message.content or "").strip()
        if not text:
            raise RuntimeError("通义千问未返回图像描述")
        return text

    def _resolve_size(self, aspect_ratio: str) -> str:
        key = aspect_ratio.strip().replace(" ", "")
        return _ASPECT_TO_SIZE.get(key, "1024*1024")

    def _extract_image_url_from_multimodal(self, data: dict[str, Any]) -> str:
        code = data.get("code") or ""
        if code and str(code).lower() not in ("", "success"):
            raise RuntimeError(
                f"千问生图失败: {data.get('message') or code} ({data})"
            )
        output = data.get("output") or {}
        for choice in output.get("choices") or []:
            message = choice.get("message") or {}
            for block in message.get("content") or []:
                if isinstance(block, dict) and block.get("image"):
                    return str(block["image"])
        raise RuntimeError(f"千问生图无图片 URL: {data.get('message') or output}")

    async def _generate_qwen_image_sync(self, prompt: str, size: str) -> str:
        """qwen-image-*：同步 multimodal-generation（见百炼文生图文档）。"""
        url = f"{self._api_root}/services/aigc/multimodal-generation/generation"
        body: dict[str, Any] = {
            "model": self._cfg.generate_model,
            "input": {
                "messages": [
                    {
                        "role": "user",
                        "content": [{"text": prompt}],
                    }
                ]
            },
            "parameters": {
                "size": size,
                "prompt_extend": True,
                "watermark": False,
            },
        }
        async with httpx.AsyncClient(timeout=self._cfg.timeout_seconds) as client:
            resp = await client.post(url, headers=self._auth_headers(), json=body)
            resp.raise_for_status()
            data = resp.json()
        return self._extract_image_url_from_multimodal(data)

    async def _submit_wan_text2image(self, prompt: str, size: str) -> str:
        url = f"{self._api_root}/services/aigc/text2image/image-synthesis"
        body: dict[str, Any] = {
            "model": self._cfg.generate_model,
            "input": {"prompt": prompt},
            "parameters": {"size": size, "n": 1},
        }
        headers = {**self._auth_headers(), "X-DashScope-Async": "enable"}

        async with httpx.AsyncClient(timeout=self._cfg.timeout_seconds) as client:
            resp = await client.post(url, headers=headers, json=body)
            resp.raise_for_status()
            data = resp.json()

        output = data.get("output") or {}
        task_id = output.get("task_id")
        if not task_id:
            raise RuntimeError(f"万相未返回 task_id: {data.get('message') or data}")
        return str(task_id)

    async def _poll_task(self, task_id: str) -> str:
        url = f"{self._api_root}/tasks/{task_id}"
        deadline = time.monotonic() + self._cfg.timeout_seconds
        interval = 2.0

        async with httpx.AsyncClient(timeout=30.0) as client:
            while time.monotonic() < deadline:
                resp = await client.get(url, headers=self._auth_headers())
                resp.raise_for_status()
                data = resp.json()
                output = data.get("output") or {}
                status = (output.get("task_status") or "").upper()

                if status == "SUCCEEDED":
                    results = output.get("results") or []
                    if not results:
                        raise RuntimeError("万相生图成功但无 results")
                    image_url = results[0].get("url")
                    if not image_url:
                        raise RuntimeError(f"万相结果无 url: {results[0]}")
                    return str(image_url)

                if status in ("FAILED", "CANCELED", "UNKNOWN"):
                    raise RuntimeError(
                        f"万相生图失败: {output.get('message') or output.get('code') or status}"
                    )

                await asyncio.sleep(interval)

        raise RuntimeError("万相生图超时，请稍后重试或增大 vision.timeoutSeconds")

    async def _download_image(self, url: str) -> tuple[bytes, str]:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            content_type = (resp.headers.get("content-type") or "image/png").split(";")[0]
            return resp.content, content_type.strip() or "image/png"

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
            user_text = f"{user_text}，风格：{style.strip()}"
        size = self._resolve_size(aspect_ratio)

        try:
            if _uses_qwen_image_api(self._cfg.generate_model):
                image_url = await self._generate_qwen_image_sync(user_text, size)
            else:
                task_id = await self._submit_wan_text2image(user_text, size)
                image_url = await self._poll_task(task_id)
            return await self._download_image(image_url)
        except httpx.HTTPStatusError as e:
            detail = e.response.text[:500] if e.response is not None else str(e)
            label = "千问生图" if _uses_qwen_image_api(self._cfg.generate_model) else "万相生图"
            raise RuntimeError(f"{label} HTTP {e.response.status_code}: {detail}") from e
        except httpx.HTTPError as e:
            label = "千问生图" if _uses_qwen_image_api(self._cfg.generate_model) else "万相生图"
            raise RuntimeError(f"{label}请求失败: {e}") from e
