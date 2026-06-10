"""将远程语音服务流转发为 SSE（供前端边收边播）。"""

from __future__ import annotations

import base64
import json
from collections.abc import AsyncIterator

from app.config.settings import VoiceConfig, get_voice_config
from app.services.voice.client import (
    iter_cosyvoice2_tts_events,
    iter_xfyun_super_tts_events,
    iter_xfyun_tts_events,
)
from app.services.voice.exceptions import VoiceServiceError
from app.services.voice.qwen_tts import iter_qwen_tts_events
from app.services.voice.qwen_tts_realtime import (
    is_qwen_tts_realtime_provider,
    iter_qwen_tts_realtime_events,
)
from app.services.voice.service import _ensure_ready
from app.services.voice.text_utils import markdown_to_plain


def _sse(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


async def iter_voice_sse(text: str, *, cfg: VoiceConfig | None = None) -> AsyncIterator[str]:
    cfg = _ensure_ready(cfg)
    plain = markdown_to_plain(text)
    if not plain:
        raise VoiceServiceError("没有可朗读的文本内容。")

    provider = (cfg.provider or "").lower()
    if is_qwen_tts_realtime_provider(cfg):
        source = iter_qwen_tts_realtime_events(plain, cfg)
    elif provider in ("qwen-tts", "qwen_tts", "aliyun-qwen-tts"):
        source = iter_qwen_tts_events(plain, cfg)
    elif provider in ("cosyvoice2", "cosyvoice", "aliyun-cosyvoice2"):
        source = iter_cosyvoice2_tts_events(plain, cfg)
    elif provider in ("xfyun-super", "xfyun_super", "spark-super-tts"):
        source = iter_xfyun_super_tts_events(plain, cfg)
    elif provider in ("xfyun", "spark-tts", "iflytek"):
        source = iter_xfyun_tts_events(plain, cfg)
    else:
        raise VoiceServiceError(f"当前 provider 不支持流式朗读：{cfg.provider}")

    async for item in source:
        ev = item.get("event")
        if ev == "start":
            yield _sse(
                "start",
                {
                    "sample_rate": item.get("sample_rate", 24000),
                    "format": item.get("format", cfg.stream_format),
                    "device": item.get("device"),
                },
            )
        elif ev == "audio":
            raw: bytes = item["data"]
            yield _sse(
                "chunk",
                {
                    "index": item.get("index", 0),
                    "format": item.get("format", cfg.stream_format),
                    "b64": base64.b64encode(raw).decode("ascii"),
                },
            )
        elif ev == "end":
            yield _sse("end", {"chunks": item.get("chunks", 0)})


def is_stream_mode(cfg: VoiceConfig | None = None) -> bool:
    cfg = cfg or get_voice_config()
    return (cfg.mode or "stream").lower() in ("stream", "ws", "websocket")
