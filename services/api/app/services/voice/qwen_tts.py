"""阿里云百炼 Qwen-TTS（HTTP/SSE）。"""

from __future__ import annotations

import base64
import json
import struct
from collections.abc import AsyncIterator
from typing import Any

import httpx

from app.config.settings import VoiceConfig
from app.services.voice.exceptions import VoiceServiceError, VoiceUpstreamError


def repair_streaming_wav_chunk(data: bytes) -> bytes:
    """修复流式 WAV 块中占位 RIFF/data 长度，便于 Web Audio decodeAudioData。"""
    if len(data) < 44 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        return data
    pcm = data[44:]
    header = bytearray(data[8:44])
    struct.pack_into("<I", header, 32, len(pcm))
    riff_size = 36 + len(pcm)
    return b"RIFF" + struct.pack("<I", riff_size) + bytes(header) + pcm


def qwen_tts_voice_configured(cfg: VoiceConfig) -> bool:
    section = cfg.qwen_tts
    return bool(section.base_url.strip() and section.api_key.strip())


def _qwen_tts_url(cfg: VoiceConfig) -> str:
    url = (cfg.qwen_tts.base_url or "").strip()
    if not url:
        raise VoiceServiceError("Qwen-TTS baseUrl 不能为空。")
    return url


def _qwen_tts_headers(cfg: VoiceConfig, *, stream: bool = False) -> dict[str, str]:
    api_key = (cfg.qwen_tts.api_key or "").strip()
    if not api_key:
        raise VoiceServiceError("Qwen-TTS apiKey 不能为空。")
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    if stream:
        headers["X-DashScope-SSE"] = "enable"
    return headers


def build_qwen_tts_speech_body(text: str, cfg: VoiceConfig) -> dict[str, Any]:
    if not qwen_tts_voice_configured(cfg):
        raise VoiceServiceError("Qwen-TTS 未配置完整，请补充 qwenTts.baseUrl 与 qwenTts.apiKey。")

    return {
        "model": cfg.qwen_tts.model,
        "input": {
            "text": text,
            "voice": cfg.qwen_tts.voice,
        },
        "parameters": {
            "format": cfg.qwen_tts.format,
            "sample_rate": cfg.qwen_tts.sample_rate,
            "volume": cfg.qwen_tts.volume,
            "speed": cfg.qwen_tts.speed,
            "pitch": cfg.qwen_tts.pitch,
        },
    }


def _extract_audio_data(payload: dict[str, Any]) -> tuple[bytes | None, str | None]:
    output = payload.get("output")
    if not isinstance(output, dict):
        return None, None
    audio = output.get("audio")
    if not isinstance(audio, dict):
        return None, None
    data_b64 = audio.get("data")
    url = audio.get("url")
    if data_b64:
        return base64.b64decode(str(data_b64)), None
    if url:
        return None, str(url)
    return None, None


async def _fetch_audio_url(url: str, cfg: VoiceConfig) -> bytes:
    try:
        async with httpx.AsyncClient(timeout=cfg.timeout_seconds) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            return resp.content
    except httpx.HTTPError as exc:
        raise VoiceUpstreamError(f"Qwen-TTS 音频下载失败：{exc}") from exc


async def call_qwen_tts_speech(sentences: list[str], cfg: VoiceConfig) -> list[bytes]:
    out: list[bytes] = []
    try:
        async with httpx.AsyncClient(timeout=cfg.timeout_seconds) as client:
            for sentence in sentences:
                body = build_qwen_tts_speech_body(sentence, cfg)
                resp = await client.post(
                    _qwen_tts_url(cfg),
                    json=body,
                    headers=_qwen_tts_headers(cfg),
                )
                resp.raise_for_status()
                payload = resp.json()
                audio_bytes, audio_url = _extract_audio_data(payload)
                if audio_bytes:
                    if (cfg.qwen_tts.format or "wav").lower() == "wav":
                        audio_bytes = repair_streaming_wav_chunk(audio_bytes)
                    out.append(audio_bytes)
                    continue
                if audio_url:
                    fetched = await _fetch_audio_url(audio_url, cfg)
                    if (cfg.qwen_tts.format or "wav").lower() == "wav":
                        fetched = repair_streaming_wav_chunk(fetched)
                    out.append(fetched)
                    continue
                raise VoiceUpstreamError("Qwen-TTS 返回结果中缺少音频数据。")
    except httpx.ConnectError as exc:
        raise VoiceServiceError(f"无法连接 Qwen-TTS 服务 {_qwen_tts_url(cfg)}。") from exc
    except httpx.TimeoutException as exc:
        raise VoiceServiceError("Qwen-TTS 语音合成超时。") from exc
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text[:500] if exc.response is not None else ""
        raise VoiceUpstreamError(
            f"Qwen-TTS 接口返回 HTTP {exc.response.status_code if exc.response else 0}"
            + (f"：{detail}" if detail else "")
        ) from exc
    except httpx.HTTPError as exc:
        raise VoiceUpstreamError(f"Qwen-TTS 请求失败：{exc}") from exc
    return out


def _parse_sse_payload(line: str) -> dict[str, Any] | None:
    stripped = line.strip()
    if not stripped.startswith("data:"):
        return None
    raw = stripped[5:].strip()
    if not raw or raw == "[DONE]":
        return None
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise VoiceUpstreamError(f"Qwen-TTS SSE 返回了无法解析的 JSON：{raw[:200]}") from exc
    return payload if isinstance(payload, dict) else None


async def iter_qwen_tts_events(text: str, cfg: VoiceConfig) -> AsyncIterator[dict[str, Any]]:
    if not text.strip():
        raise VoiceServiceError("没有可朗读的文本内容。")

    body = build_qwen_tts_speech_body(text, cfg)
    chunk_index = 0
    yielded_start = False
    try:
        async with httpx.AsyncClient(timeout=cfg.timeout_seconds) as client:
            async with client.stream(
                "POST",
                _qwen_tts_url(cfg),
                json=body,
                headers=_qwen_tts_headers(cfg, stream=True),
            ) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    payload = _parse_sse_payload(line)
                    if payload is None:
                        continue
                    if not yielded_start:
                        yielded_start = True
                        yield {
                            "event": "start",
                            "format": cfg.qwen_tts.format,
                            "sample_rate": cfg.qwen_tts.sample_rate,
                        }

                    audio_bytes, audio_url = _extract_audio_data(payload)
                    if audio_bytes:
                        if (cfg.qwen_tts.format or "wav").lower() == "wav":
                            audio_bytes = repair_streaming_wav_chunk(audio_bytes)
                        yield {
                            "event": "audio",
                            "index": chunk_index,
                            "format": cfg.qwen_tts.format,
                            "data": audio_bytes,
                        }
                        chunk_index += 1
                    elif audio_url:
                        audio_bytes = await _fetch_audio_url(audio_url, cfg)
                        if (cfg.qwen_tts.format or "wav").lower() == "wav":
                            audio_bytes = repair_streaming_wav_chunk(audio_bytes)
                        yield {
                            "event": "audio",
                            "index": chunk_index,
                            "format": cfg.qwen_tts.format,
                            "data": audio_bytes,
                        }
                        chunk_index += 1

                    finish_reason = str(payload.get("output", {}).get("finish_reason", "")).lower()
                    if finish_reason in ("stop", "finished", "end"):
                        yield {"event": "end", "chunks": chunk_index}
                        return

        if yielded_start:
            yield {"event": "end", "chunks": chunk_index}
    except httpx.ConnectError as exc:
        raise VoiceServiceError(f"无法连接 Qwen-TTS 服务 {_qwen_tts_url(cfg)}。") from exc
    except httpx.TimeoutException as exc:
        raise VoiceServiceError("Qwen-TTS 流式语音合成超时。") from exc
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text[:500] if exc.response is not None else ""
        raise VoiceUpstreamError(
            f"Qwen-TTS 接口返回 HTTP {exc.response.status_code if exc.response else 0}"
            + (f"：{detail}" if detail else "")
        ) from exc
    except httpx.HTTPError as exc:
        raise VoiceUpstreamError(f"Qwen-TTS 请求失败：{exc}") from exc


async def check_qwen_tts_http_reachable(cfg: VoiceConfig) -> bool:
    if not qwen_tts_voice_configured(cfg):
        return False
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                _qwen_tts_url(cfg),
                json=build_qwen_tts_speech_body("测试", cfg),
                headers=_qwen_tts_headers(cfg),
            )
            return resp.status_code < 500
    except Exception:
        return False
