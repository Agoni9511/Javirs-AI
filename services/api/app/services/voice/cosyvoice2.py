from __future__ import annotations

import base64
import json
from collections.abc import AsyncIterator
from typing import Any

import httpx

from app.config.settings import VoiceConfig
from app.services.voice.exceptions import VoiceServiceError, VoiceUpstreamError


def cosyvoice2_voice_configured(cfg: VoiceConfig) -> bool:
    section = cfg.cosyvoice2
    return bool(section.base_url.strip() and section.token.strip())


def cosyvoice2_synthesis_configured(cfg: VoiceConfig) -> bool:
    return cosyvoice2_voice_configured(cfg) and bool(
        cfg.cosyvoice2.reference_audio_id.strip()
    )


def _cosyvoice2_root(cfg: VoiceConfig) -> str:
    root = (cfg.cosyvoice2.base_url or cfg.base_url or "").strip().rstrip("/")
    if not root:
        raise VoiceServiceError("CosyVoice2 baseUrl 不能为空。")
    return root


def _cosyvoice2_headers(cfg: VoiceConfig) -> dict[str, str]:
    token = (cfg.cosyvoice2.token or "").strip()
    if not token:
        raise VoiceServiceError("CosyVoice2 token 不能为空。")
    return {
        "Authorization": f"Bearer {token}",
    }


def build_cosyvoice2_speech_body(
    text: str,
    cfg: VoiceConfig,
    *,
    stream: bool,
) -> dict[str, Any]:
    if not cosyvoice2_synthesis_configured(cfg):
        raise VoiceServiceError(
            "CosyVoice2 未配置完整，请补充 cosyvoice2.baseUrl、cosyvoice2.token、"
            "cosyvoice2.referenceAudioId。"
        )

    input_payload: dict[str, Any] = {
        "text": text,
        "mode": cfg.cosyvoice2.mode,
        "reference_audio_id": cfg.cosyvoice2.reference_audio_id,
    }
    if cfg.cosyvoice2.instruct.strip():
        input_payload["instruct"] = cfg.cosyvoice2.instruct.strip()

    return {
        "model": cfg.cosyvoice2.model,
        "input": input_payload,
        "parameters": {
            "output_format": cfg.cosyvoice2.output_format,
            "sample_rate": cfg.cosyvoice2.sample_rate,
            "bit_rate": cfg.cosyvoice2.bit_rate,
            "volume": cfg.cosyvoice2.volume,
            "speed": cfg.cosyvoice2.speed,
        },
        "stream": stream,
    }


def normalize_reference_audio_item(raw: dict[str, Any]) -> dict[str, Any]:
    data = raw.get("data") if isinstance(raw.get("data"), dict) else raw
    return {
        "id": str(
            data.get("id")
            or data.get("reference_audio_id")
            or data.get("referenceAudioId")
            or ""
        ),
        "text": str(data.get("text") or data.get("content") or ""),
        "audioName": str(
            data.get("audio_name")
            or data.get("audioName")
            or data.get("name")
            or data.get("filename")
            or ""
        ),
        "createdAt": str(
            data.get("gmt_create")
            or data.get("created_at")
            or data.get("createdAt")
            or ""
        ),
    }


def _extract_reference_audio_list(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [normalize_reference_audio_item(item) for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict):
        for key in ("data", "items", "list", "reference_audios", "referenceAudios"):
            value = payload.get(key)
            if isinstance(value, list):
                return [
                    normalize_reference_audio_item(item) for item in value if isinstance(item, dict)
                ]
    return []


def _extract_audio_base64(payload: dict[str, Any]) -> str:
    output = payload.get("output")
    if isinstance(output, dict):
        audio = output.get("audio")
        if isinstance(audio, dict) and audio.get("data"):
            return str(audio["data"])

    audio = payload.get("audio")
    if isinstance(audio, dict) and audio.get("data"):
        return str(audio["data"])

    raise VoiceUpstreamError("CosyVoice2 返回结果中缺少音频数据。")


def _decode_audio_payload(payload: dict[str, Any]) -> bytes:
    data_b64 = _extract_audio_base64(payload)
    try:
        return base64.b64decode(data_b64)
    except Exception as exc:  # pragma: no cover - defensive
        raise VoiceUpstreamError("CosyVoice2 返回的音频数据无法解码。") from exc


def _parse_sse_line(line: str) -> dict[str, Any] | None:
    stripped = line.strip()
    if not stripped.startswith("data:"):
        return None
    raw = stripped[5:].strip()
    if not raw or raw == "[DONE]":
        return None
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise VoiceUpstreamError(f"CosyVoice2 SSE 返回了无法解析的 JSON：{raw[:200]}") from exc
    if not isinstance(payload, dict):
        return None
    return payload


async def iter_cosyvoice2_tts_events(
    text: str,
    cfg: VoiceConfig,
) -> AsyncIterator[dict[str, Any]]:
    if not text.strip():
        raise VoiceServiceError("没有可朗读的文本内容。")

    url = f"{_cosyvoice2_root(cfg)}/api/v1/audio/speech"
    body = build_cosyvoice2_speech_body(text, cfg, stream=True)
    headers = _cosyvoice2_headers(cfg)
    headers["Content-Type"] = "application/json"
    chunk_index = 0
    yielded_start = False

    try:
        async with httpx.AsyncClient(timeout=cfg.timeout_seconds) as client:
            async with client.stream("POST", url, json=body, headers=headers) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    payload = _parse_sse_line(line)
                    if payload is None:
                        continue

                    output = payload.get("output")
                    audio_meta = output.get("audio") if isinstance(output, dict) else None
                    if not yielded_start:
                        yielded_start = True
                        yield {
                            "event": "start",
                            "format": cfg.cosyvoice2.output_format,
                            "sample_rate": cfg.cosyvoice2.sample_rate,
                        }

                    if isinstance(audio_meta, dict) and audio_meta.get("data"):
                        yield {
                            "event": "audio",
                            "index": chunk_index,
                            "format": cfg.cosyvoice2.output_format,
                            "data": _decode_audio_payload(payload),
                        }
                        chunk_index += 1

                    finish_reason = str(payload.get("finish_reason") or "").strip().lower()
                    if finish_reason in ("stop", "finished", "end"):
                        yield {"event": "end", "chunks": chunk_index}
                        return

        if yielded_start:
            yield {"event": "end", "chunks": chunk_index}
    except httpx.ConnectError as exc:
        raise VoiceServiceError(f"无法连接 CosyVoice2 服务 {_cosyvoice2_root(cfg)}。") from exc
    except httpx.TimeoutException as exc:
        raise VoiceServiceError("CosyVoice2 流式语音合成超时。") from exc
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text[:500] if exc.response is not None else ""
        raise VoiceUpstreamError(
            f"CosyVoice2 接口返回 HTTP {exc.response.status_code if exc.response else 0}"
            + (f"：{detail}" if detail else "")
        ) from exc
    except httpx.HTTPError as exc:
        raise VoiceUpstreamError(f"CosyVoice2 请求失败：{exc}") from exc


async def call_cosyvoice2_speech(
    sentences: list[str],
    cfg: VoiceConfig,
) -> list[bytes]:
    url = f"{_cosyvoice2_root(cfg)}/api/v1/audio/speech"
    headers = _cosyvoice2_headers(cfg)
    headers["Content-Type"] = "application/json"
    out: list[bytes] = []
    try:
        async with httpx.AsyncClient(timeout=cfg.timeout_seconds) as client:
            for sentence in sentences:
                body = build_cosyvoice2_speech_body(sentence, cfg, stream=False)
                resp = await client.post(url, json=body, headers=headers)
                resp.raise_for_status()
                out.append(_decode_audio_payload(resp.json()))
    except httpx.ConnectError as exc:
        raise VoiceServiceError(f"无法连接 CosyVoice2 服务 {_cosyvoice2_root(cfg)}。") from exc
    except httpx.TimeoutException as exc:
        raise VoiceServiceError("CosyVoice2 语音合成超时。") from exc
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text[:500] if exc.response is not None else ""
        raise VoiceUpstreamError(
            f"CosyVoice2 接口返回 HTTP {exc.response.status_code if exc.response else 0}"
            + (f"：{detail}" if detail else "")
        ) from exc
    except httpx.HTTPError as exc:
        raise VoiceUpstreamError(f"CosyVoice2 请求失败：{exc}") from exc
    return out


async def check_cosyvoice2_http_reachable(cfg: VoiceConfig) -> bool:
    if not cosyvoice2_voice_configured(cfg):
        return False
    url = f"{_cosyvoice2_root(cfg)}/api/v1/audio/reference_audio"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(url, headers=_cosyvoice2_headers(cfg))
            return resp.status_code < 500
    except Exception:
        return False


async def list_cosyvoice2_reference_audios(cfg: VoiceConfig) -> list[dict[str, Any]]:
    if not cosyvoice2_voice_configured(cfg):
        raise VoiceServiceError("CosyVoice2 未配置完整，请先填写 baseUrl 与 token。")
    url = f"{_cosyvoice2_root(cfg)}/api/v1/audio/reference_audio"
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(url, headers=_cosyvoice2_headers(cfg))
            resp.raise_for_status()
            return _extract_reference_audio_list(resp.json())
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text[:500] if exc.response is not None else ""
        raise VoiceUpstreamError(
            f"CosyVoice2 参考音频列表请求失败（HTTP {exc.response.status_code if exc.response else 0}）"
            + (f"：{detail}" if detail else "")
        ) from exc
    except httpx.HTTPError as exc:
        raise VoiceUpstreamError(f"CosyVoice2 参考音频列表请求失败：{exc}") from exc


async def upload_cosyvoice2_reference_audio(
    cfg: VoiceConfig,
    *,
    filename: str,
    content: bytes,
    text: str,
) -> dict[str, Any]:
    if not cosyvoice2_voice_configured(cfg):
        raise VoiceServiceError("CosyVoice2 未配置完整，请先填写 baseUrl 与 token。")
    url = f"{_cosyvoice2_root(cfg)}/api/v1/audio/reference_audio"
    files = {"file": (filename, content, "audio/wav")}
    data = {"text": text}
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                url,
                headers=_cosyvoice2_headers(cfg),
                files=files,
                data=data,
            )
            resp.raise_for_status()
            payload = resp.json()
            if isinstance(payload, dict):
                if isinstance(payload.get("data"), dict):
                    return normalize_reference_audio_item(payload["data"])
                return normalize_reference_audio_item(payload)
            raise VoiceUpstreamError("CosyVoice2 上传参考音频返回格式异常。")
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text[:500] if exc.response is not None else ""
        raise VoiceUpstreamError(
            f"CosyVoice2 上传参考音频失败（HTTP {exc.response.status_code if exc.response else 0}）"
            + (f"：{detail}" if detail else "")
        ) from exc
    except httpx.HTTPError as exc:
        raise VoiceUpstreamError(f"CosyVoice2 上传参考音频失败：{exc}") from exc


async def delete_cosyvoice2_reference_audio(cfg: VoiceConfig, reference_audio_id: str) -> None:
    if not cosyvoice2_voice_configured(cfg):
        raise VoiceServiceError("CosyVoice2 未配置完整，请先填写 baseUrl 与 token。")
    url = f"{_cosyvoice2_root(cfg)}/api/v1/audio/reference_audio/{reference_audio_id}"
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.delete(url, headers=_cosyvoice2_headers(cfg))
            resp.raise_for_status()
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text[:500] if exc.response is not None else ""
        raise VoiceUpstreamError(
            f"CosyVoice2 删除参考音频失败（HTTP {exc.response.status_code if exc.response else 0}）"
            + (f"：{detail}" if detail else "")
        ) from exc
    except httpx.HTTPError as exc:
        raise VoiceUpstreamError(f"CosyVoice2 删除参考音频失败：{exc}") from exc
