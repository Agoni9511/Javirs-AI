"""阿里云 Qwen-TTS Realtime API（WebSocket）。"""

from __future__ import annotations

import asyncio
import base64
import json
import struct
import uuid
from collections.abc import AsyncIterator
from typing import Any
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from app.config.settings import VoiceConfig
from app.services.voice.exceptions import VoiceServiceError, VoiceUpstreamError

try:
    import websockets
    from websockets.exceptions import WebSocketException
except ImportError:  # pragma: no cover
    websockets = None  # type: ignore[assignment]
    WebSocketException = Exception  # type: ignore[misc, assignment]

REALTIME_PROVIDER_ALIASES = frozenset(
    {
        "qwen-tts-realtime",
        "qwen_tts_realtime",
        "aliyun-qwen-tts-realtime",
    }
)


def is_qwen_tts_realtime_provider(cfg: VoiceConfig) -> bool:
    return (cfg.provider or "").lower().replace("_", "-") in REALTIME_PROVIDER_ALIASES


def qwen_tts_realtime_configured(cfg: VoiceConfig) -> bool:
    return bool(_resolve_api_key(cfg))


def _resolve_api_key(cfg: VoiceConfig) -> str:
    key = (cfg.qwen_tts_realtime.api_key or cfg.qwen_tts.api_key or "").strip()
    return key


def _resolve_voice(cfg: VoiceConfig) -> str:
    voice = (cfg.qwen_tts_realtime.voice or cfg.qwen_tts.voice or "Cherry").strip()
    return voice or "Cherry"


def _new_event_id() -> str:
    return f"event_{uuid.uuid4().hex}"


def _realtime_error_message(payload: dict[str, Any]) -> str:
    err = payload.get("error")
    if isinstance(err, dict):
        code = str(err.get("code", "")).strip()
        message = str(err.get("message", "")).strip()
        if code and message:
            return f"{code}: {message}"
        if message:
            return message
        if code:
            return code
    return str(payload)


def build_realtime_ws_url(cfg: VoiceConfig) -> str:
    section = cfg.qwen_tts_realtime
    raw = (section.ws_url or "wss://dashscope.aliyuncs.com/api-ws/v1/realtime").strip()
    model = (section.model or "qwen3-tts-flash-realtime").strip()
    parsed = urlparse(raw)
    query = parse_qs(parsed.query, keep_blank_values=True)
    if model and "model" not in query:
        query["model"] = [model]
    new_query = urlencode({k: v[0] for k, v in query.items() if v})
    return urlunparse(
        (
            parsed.scheme,
            parsed.netloc,
            parsed.path,
            parsed.params,
            new_query,
            parsed.fragment,
        )
    )


def build_ws_headers(cfg: VoiceConfig) -> dict[str, str]:
    api_key = _resolve_api_key(cfg)
    if not api_key:
        raise VoiceServiceError(
            "Qwen-TTS Realtime 未配置 apiKey。请在 voice.qwenTtsRealtime.apiKey "
            "或 voice.qwenTts.apiKey 中填写百炼 API Key。"
        )
    headers = {
        "Authorization": f"Bearer {api_key}",
        "user-agent": "Jarvis/1.0",
    }
    workspace_id = (cfg.qwen_tts_realtime.workspace_id or "").strip()
    if workspace_id:
        headers["X-DashScope-WorkSpace"] = workspace_id
    return headers


def build_session_update_body(cfg: VoiceConfig) -> dict[str, Any]:
    section = cfg.qwen_tts_realtime
    session: dict[str, Any] = {
        "voice": _resolve_voice(cfg),
        "mode": section.mode or "server_commit",
        "language_type": section.language_type or "Chinese",
        "response_format": section.response_format or "pcm",
        "sample_rate": section.sample_rate,
        "speech_rate": section.speech_rate,
        "volume": section.volume,
        "pitch_rate": section.pitch_rate,
    }
    instructions = (section.instructions or "").strip()
    if instructions:
        session["instructions"] = instructions
        session["optimize_instructions"] = section.optimize_instructions
    return {
        "event_id": _new_event_id(),
        "type": "session.update",
        "session": session,
    }


def pcm16_to_wav(pcm: bytes, *, sample_rate: int, channels: int = 1) -> bytes:
    bits = 16
    byte_rate = sample_rate * channels * bits // 8
    block_align = channels * bits // 8
    data_size = len(pcm)
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + data_size,
        b"WAVE",
        b"fmt ",
        16,
        1,
        channels,
        sample_rate,
        byte_rate,
        block_align,
        bits,
        b"data",
        data_size,
    )
    return header + pcm


async def _send_json(ws: Any, payload: dict[str, Any]) -> None:
    await ws.send(json.dumps(payload, ensure_ascii=False))


async def _recv_json(ws: Any, timeout: float) -> dict[str, Any]:
    try:
        message = await asyncio.wait_for(ws.recv(), timeout=timeout)
    except asyncio.TimeoutError as exc:
        raise VoiceServiceError("Qwen-TTS Realtime WebSocket 接收超时。") from exc
    if not isinstance(message, str):
        raise VoiceUpstreamError("Qwen-TTS Realtime 返回了无法解析的二进制消息。")
    try:
        payload = json.loads(message)
    except json.JSONDecodeError as exc:
        raise VoiceUpstreamError(f"Qwen-TTS Realtime 返回了无效 JSON：{message[:200]}") from exc
    if not isinstance(payload, dict):
        raise VoiceUpstreamError("Qwen-TTS Realtime 返回了无效的事件结构。")
    return payload


async def _wait_for_session_created(ws: Any, timeout: float) -> dict[str, Any]:
    while True:
        payload = await _recv_json(ws, timeout)
        event_type = str(payload.get("type", ""))
        if event_type == "session.created":
            return payload
        if event_type == "error":
            raise VoiceUpstreamError(
                f"Qwen-TTS Realtime 握手失败：{_realtime_error_message(payload)}"
            )


async def iter_qwen_tts_realtime_events(
    text: str,
    cfg: VoiceConfig,
) -> AsyncIterator[dict[str, Any]]:
    if websockets is None:
        raise VoiceServiceError(
            "未安装 websockets。请在 services/api 虚拟环境中执行：pip install websockets"
        )
    plain = text.strip()
    if not plain:
        raise VoiceServiceError("没有可朗读的文本内容。")

    url = build_realtime_ws_url(cfg)
    headers = build_ws_headers(cfg)
    section = cfg.qwen_tts_realtime
    audio_format = (section.response_format or "pcm").lower()
    sample_rate = section.sample_rate

    try:
        async with websockets.connect(
            url,
            additional_headers=headers,
            max_size=None,
            open_timeout=30,
            close_timeout=10,
        ) as ws:
            await _wait_for_session_created(ws, cfg.timeout_seconds)
            await _send_json(ws, build_session_update_body(cfg))
            await _send_json(
                ws,
                {
                    "event_id": _new_event_id(),
                    "type": "input_text_buffer.append",
                    "text": plain,
                },
            )
            await _send_json(
                ws,
                {
                    "event_id": _new_event_id(),
                    "type": "input_text_buffer.commit",
                },
            )
            await _send_json(
                ws,
                {
                    "event_id": _new_event_id(),
                    "type": "session.finish",
                },
            )

            chunk_index = 0
            yielded_start = False
            while True:
                payload = await _recv_json(ws, cfg.timeout_seconds)
                event_type = str(payload.get("type", ""))
                if event_type == "error":
                    raise VoiceUpstreamError(
                        f"Qwen-TTS Realtime 合成失败：{_realtime_error_message(payload)}"
                    )
                if event_type == "response.audio.delta":
                    delta = payload.get("delta")
                    if delta:
                        if not yielded_start:
                            yielded_start = True
                            yield {
                                "event": "start",
                                "format": audio_format,
                                "sample_rate": sample_rate,
                            }
                        yield {
                            "event": "audio",
                            "index": chunk_index,
                            "format": audio_format,
                            "data": base64.b64decode(str(delta)),
                        }
                        chunk_index += 1
                    continue
                if event_type == "session.finished":
                    if not yielded_start:
                        raise VoiceUpstreamError("Qwen-TTS Realtime 未返回音频数据。")
                    yield {"event": "end", "chunks": chunk_index}
                    break
    except VoiceServiceError:
        raise
    except VoiceUpstreamError:
        raise
    except WebSocketException as exc:
        raise VoiceUpstreamError(f"Qwen-TTS Realtime WebSocket 异常：{exc}") from exc
    except OSError as exc:
        raise VoiceServiceError(f"无法连接 Qwen-TTS Realtime {url}：{exc}") from exc


async def call_qwen_tts_realtime_speech(
    sentences: list[str],
    cfg: VoiceConfig,
) -> list[bytes]:
    out: list[bytes] = []
    sample_rate = cfg.qwen_tts_realtime.sample_rate
    for sentence in sentences:
        pcm = bytearray()
        async for item in iter_qwen_tts_realtime_events(sentence, cfg):
            if item.get("event") == "audio":
                pcm.extend(item["data"])
        if not pcm:
            raise VoiceUpstreamError("Qwen-TTS Realtime 未返回音频数据。")
        out.append(pcm16_to_wav(bytes(pcm), sample_rate=sample_rate))
    return out


async def check_qwen_tts_realtime_reachable(cfg: VoiceConfig) -> bool:
    if not qwen_tts_realtime_configured(cfg):
        return False
    url = build_realtime_ws_url(cfg)
    headers = build_ws_headers(cfg)
    try:
        async with websockets.connect(
            url,
            additional_headers=headers,
            max_size=None,
            open_timeout=10,
            close_timeout=5,
        ) as ws:
            payload = await _wait_for_session_created(ws, 10.0)
            return str(payload.get("type", "")) == "session.created"
    except Exception:
        return False
