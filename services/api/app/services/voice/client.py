"""调用远程语音服务或 OpenAI 兼容接口。"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
from datetime import UTC, datetime
from collections.abc import AsyncIterator
from typing import Any
from urllib.parse import urlencode, urlparse

import httpx

from app.config.settings import VoiceConfig
from app.services.voice.cosyvoice2 import (
    call_cosyvoice2_speech,
    iter_cosyvoice2_tts_events,
)
from app.services.voice.exceptions import VoiceServiceError, VoiceUpstreamError
from app.services.voice.qwen_tts import call_qwen_tts_speech, iter_qwen_tts_events
from app.services.voice.qwen_tts_realtime import (
    call_qwen_tts_realtime_speech,
    is_qwen_tts_realtime_provider,
)

try:
    import websockets
    from websockets.exceptions import WebSocketException
except ImportError:  # pragma: no cover
    websockets = None  # type: ignore[assignment]
    WebSocketException = Exception  # type: ignore[misc, assignment]

_XFYUN_DEFAULTS: dict[str, Any] = {
    "sfl": 1,
    "tte": "UTF8",
    "auf": "audio/L16;rate=16000",
    "aue": "lame",
    "speed": 50,
    "volume": 50,
    "pitch": 50,
    "reg": "0",
    "rdn": "0",
}

def _xfyun_provider(cfg: VoiceConfig) -> bool:
    return (cfg.provider or "").lower() in ("xfyun", "spark-tts", "iflytek")


def _cosyvoice2_provider(cfg: VoiceConfig) -> bool:
    return (cfg.provider or "").lower() in ("cosyvoice2", "cosyvoice", "aliyun-cosyvoice2")


def _qwen_tts_provider(cfg: VoiceConfig) -> bool:
    return (cfg.provider or "").lower() in ("qwen-tts", "qwen_tts", "aliyun-qwen-tts")


def _xfyun_super_provider(cfg: VoiceConfig) -> bool:
    return (cfg.provider or "").lower() in ("xfyun-super", "xfyun_super", "spark-super-tts")


def build_openai_speech_body(text: str, cfg: VoiceConfig) -> dict[str, Any]:
    return {
        "model": "tts-1",
        "input": text,
        "voice": cfg.openai_voice,
        "response_format": "mp3",
        "stream": False,
    }


def xfyun_voice_configured(cfg: VoiceConfig) -> bool:
    return all(
        (
            cfg.xfyun_app_id.strip(),
            cfg.xfyun_api_key.strip(),
            cfg.xfyun_api_secret.strip(),
        )
    )


def xfyun_super_voice_configured(cfg: VoiceConfig) -> bool:
    return all(
        (
            cfg.xfyun_super_app_id.strip(),
            cfg.xfyun_super_api_key.strip(),
            cfg.xfyun_super_api_secret.strip(),
        )
    )


def build_xfyun_auth_url(
    cfg: VoiceConfig,
    *,
    date_rfc1123: str | None = None,
) -> str:
    if not xfyun_voice_configured(cfg):
        raise VoiceServiceError(
            "讯飞语音未配置完整，请补充 xfyunAppId、xfyunApiKey、xfyunApiSecret。"
        )

    raw_url = (cfg.base_url or "").strip() or "wss://tts-api.xfyun.cn/v2/tts"
    parsed = urlparse(raw_url)
    if parsed.scheme not in ("ws", "wss"):
        raise VoiceServiceError("讯飞语音 baseUrl 必须是 ws:// 或 wss:// 地址。")
    host = parsed.netloc
    path = parsed.path or "/v2/tts"
    date_str = date_rfc1123 or datetime.now(UTC).strftime("%a, %d %b %Y %H:%M:%S GMT")
    signature_origin = f"host: {host}\ndate: {date_str}\nGET {path} HTTP/1.1"
    signature = base64.b64encode(
        hmac.new(
            cfg.xfyun_api_secret.encode("utf-8"),
            signature_origin.encode("utf-8"),
            digestmod=hashlib.sha256,
        ).digest()
    ).decode("ascii")
    authorization_origin = (
        f'api_key="{cfg.xfyun_api_key}", algorithm="hmac-sha256", '
        f'headers="host date request-line", signature="{signature}"'
    )
    query = urlencode(
        {
            "authorization": base64.b64encode(
                authorization_origin.encode("utf-8")
            ).decode("ascii"),
            "date": date_str,
            "host": host,
        }
    )
    return f"{parsed.scheme}://{host}{path}?{query}"


def build_xfyun_super_auth_url(
    cfg: VoiceConfig,
    *,
    date_rfc1123: str | None = None,
) -> str:
    if not xfyun_super_voice_configured(cfg):
        raise VoiceServiceError(
            "讯飞超拟人语音未配置完整，请补充 xfyunSuperAppId、xfyunSuperApiKey、xfyunSuperApiSecret。"
        )

    raw_url = (cfg.base_url or "").strip()
    if not raw_url:
        raise VoiceServiceError("讯飞超拟人语音 baseUrl 不能为空。")

    parsed = urlparse(raw_url)
    if parsed.scheme not in ("ws", "wss"):
        raise VoiceServiceError("讯飞超拟人语音 baseUrl 必须是 ws:// 或 wss:// 地址。")
    host = parsed.netloc
    path = parsed.path or "/"
    date_str = date_rfc1123 or datetime.now(UTC).strftime("%a, %d %b %Y %H:%M:%S GMT")
    signature_origin = f"host: {host}\ndate: {date_str}\nGET {path} HTTP/1.1"
    signature = base64.b64encode(
        hmac.new(
            cfg.xfyun_super_api_secret.encode("utf-8"),
            signature_origin.encode("utf-8"),
            digestmod=hashlib.sha256,
        ).digest()
    ).decode("ascii")
    authorization_origin = (
        f'api_key="{cfg.xfyun_super_api_key}", algorithm="hmac-sha256", '
        f'headers="host date request-line", signature="{signature}"'
    )
    query = urlencode(
        {
            "authorization": base64.b64encode(
                authorization_origin.encode("utf-8")
            ).decode("ascii"),
            "date": date_str,
            "host": host,
        }
    )
    return f"{parsed.scheme}://{host}{path}?{query}"


def build_xfyun_tts_request(text: str, cfg: VoiceConfig) -> dict[str, Any]:
    business = dict(_XFYUN_DEFAULTS)
    business.update(
        {
            "vcn": cfg.xfyun_vcn,
            "tte": cfg.xfyun_tte,
            "auf": cfg.xfyun_auf,
            "aue": cfg.xfyun_aue,
            "speed": cfg.xfyun_speed,
            "volume": cfg.xfyun_volume,
            "pitch": cfg.xfyun_pitch,
            "reg": cfg.xfyun_reg,
            "rdn": cfg.xfyun_rdn,
        }
    )
    return {
        "common": {"app_id": cfg.xfyun_app_id},
        "business": business,
        "data": {
            "status": 2,
            "text": base64.b64encode(text.encode("utf-8")).decode("ascii"),
        },
    }


def build_xfyun_super_tts_request(text: str, cfg: VoiceConfig) -> dict[str, Any]:
    audio = {
        "encoding": cfg.xfyun_super_audio_encoding,
        "sample_rate": cfg.xfyun_super_audio_sample_rate,
        "channels": cfg.xfyun_super_audio_channels,
        "bit_depth": cfg.xfyun_super_audio_bit_depth,
        "frame_size": cfg.xfyun_super_audio_frame_size,
    }
    return {
        "header": {
            "app_id": cfg.xfyun_super_app_id,
            "status": 2,
        },
        "parameter": {
            "oral": {
                "oral_level": cfg.xfyun_super_oral_level,
                "spark_assist": cfg.xfyun_super_spark_assist,
            },
            "tts": {
                "vcn": cfg.xfyun_super_vcn,
                "speed": cfg.xfyun_super_speed,
                "volume": cfg.xfyun_super_volume,
                "pitch": cfg.xfyun_super_pitch,
                "bgs": cfg.xfyun_super_bgs,
                "reg": cfg.xfyun_super_reg,
                "rdn": cfg.xfyun_super_rdn,
                "rhy": cfg.xfyun_super_rhy,
                "audio": audio,
            },
        },
        "payload": {
            "text": {
                "encoding": "utf8",
                "format": "plain",
                "status": 2,
                "seq": 0,
                "text": base64.b64encode(text.encode("utf-8")).decode("ascii"),
            }
        },
    }


def _xfyun_audio_format(cfg: VoiceConfig) -> str:
    aue = (cfg.xfyun_aue or "").strip().lower()
    if aue == "lame":
        return "mp3"
    if aue == "raw":
        return "pcm"
    return aue or "mp3"


def _xfyun_super_audio_format(cfg: VoiceConfig) -> str:
    encoding = (cfg.xfyun_super_audio_encoding or "").strip().lower()
    if encoding == "lame":
        return "mp3"
    if encoding in ("raw", "pcm"):
        return "pcm"
    if encoding in ("speex", "speex-wb"):
        return "speex"
    return encoding or "mp3"


def _xfyun_error_message(code: int, message: str) -> str:
    detail = message.strip() or "未知错误"
    return f"讯飞语音合成失败（code={code}）：{detail}"


async def iter_xfyun_tts_events(
    text: str,
    cfg: VoiceConfig,
) -> AsyncIterator[dict[str, Any]]:
    if websockets is None:
        raise VoiceServiceError(
            "未安装 websockets。请在 services/api 虚拟环境中执行：pip install websockets"
        )
    if not text.strip():
        raise VoiceServiceError("没有可朗读的文本内容。")

    url = build_xfyun_auth_url(cfg)
    payload = build_xfyun_tts_request(text, cfg)
    chunk_index = 0
    try:
        async with websockets.connect(
            url,
            max_size=None,
            open_timeout=30,
            close_timeout=10,
        ) as ws:
            await ws.send(json.dumps(payload, ensure_ascii=False))
            yield {
                "event": "start",
                "format": _xfyun_audio_format(cfg),
            }
            while True:
                try:
                    message = await asyncio.wait_for(ws.recv(), timeout=cfg.timeout_seconds)
                except asyncio.TimeoutError as e:
                    raise VoiceServiceError("讯飞语音 WebSocket 接收超时。") from e
                if not isinstance(message, str):
                    raise VoiceUpstreamError("讯飞语音返回了无法解析的二进制消息。")
                data = json.loads(message)
                code = int(data.get("code", 0) or 0)
                if code != 0:
                    raise VoiceUpstreamError(
                        _xfyun_error_message(code, str(data.get("message", "")))
                    )
                payload_data = data.get("data") or {}
                audio_b64 = payload_data.get("audio")
                if audio_b64:
                    yield {
                        "event": "audio",
                        "index": chunk_index,
                        "format": _xfyun_audio_format(cfg),
                        "data": base64.b64decode(audio_b64),
                    }
                    chunk_index += 1
                if int(payload_data.get("status", 1) or 1) == 2:
                    yield {"event": "end", "chunks": chunk_index}
                    break
    except VoiceServiceError:
        raise
    except VoiceUpstreamError:
        raise
    except WebSocketException as e:
        raise VoiceUpstreamError(f"讯飞语音 WebSocket 异常：{e}") from e
    except OSError as e:
        raise VoiceServiceError(f"无法连接讯飞语音服务 {cfg.base_url}：{e}") from e


async def iter_xfyun_super_tts_events(
    text: str,
    cfg: VoiceConfig,
) -> AsyncIterator[dict[str, Any]]:
    if websockets is None:
        raise VoiceServiceError(
            "未安装 websockets。请在 services/api 虚拟环境中执行：pip install websockets"
        )
    if not text.strip():
        raise VoiceServiceError("没有可朗读的文本内容。")

    url = build_xfyun_super_auth_url(cfg)
    payload = build_xfyun_super_tts_request(text, cfg)
    chunk_index = 0
    try:
        async with websockets.connect(
            url,
            max_size=None,
            open_timeout=30,
            close_timeout=10,
        ) as ws:
            await ws.send(json.dumps(payload, ensure_ascii=False))
            yield {
                "event": "start",
                "format": _xfyun_super_audio_format(cfg),
                "sample_rate": cfg.xfyun_super_audio_sample_rate,
            }
            while True:
                try:
                    message = await asyncio.wait_for(ws.recv(), timeout=cfg.timeout_seconds)
                except asyncio.TimeoutError as e:
                    raise VoiceServiceError("讯飞超拟人语音 WebSocket 接收超时。") from e
                if not isinstance(message, str):
                    raise VoiceUpstreamError("讯飞超拟人语音返回了无法解析的二进制消息。")
                data = json.loads(message)
                header = data.get("header") or {}
                code = int(header.get("code", 0) or 0)
                if code != 0:
                    message_text = str(header.get("message", "") or data.get("message", ""))
                    raise VoiceUpstreamError(
                        f"讯飞超拟人语音合成失败（code={code}）：{message_text.strip() or '未知错误'}"
                    )

                payload_data = data.get("payload") or {}
                audio_data = payload_data.get("audio") or {}
                audio_b64 = audio_data.get("audio")
                if audio_b64:
                    yield {
                        "event": "audio",
                        "index": chunk_index,
                        "format": _xfyun_super_audio_format(cfg),
                        "data": base64.b64decode(audio_b64),
                    }
                    chunk_index += 1
                if int(audio_data.get("status", 1) or 1) == 2:
                    yield {"event": "end", "chunks": chunk_index}
                    break
    except VoiceServiceError:
        raise
    except VoiceUpstreamError:
        raise
    except WebSocketException as e:
        raise VoiceUpstreamError(f"讯飞超拟人语音 WebSocket 异常：{e}") from e
    except OSError as e:
        raise VoiceServiceError(f"无法连接讯飞超拟人语音服务 {cfg.base_url}：{e}") from e


def _format_upstream_error(status: int, body: str, cfg: VoiceConfig) -> str:
    detail = body.strip()
    if detail:
        try:
            parsed = json.loads(detail)
            if isinstance(parsed, dict):
                for key in ("detail", "message", "error", "msg"):
                    val = parsed.get(key)
                    if val:
                        detail = str(val) if not isinstance(val, list) else "; ".join(
                            str(x) for x in val
                        )
                        break
        except json.JSONDecodeError:
            pass
        detail = detail[:800]

    msg = f"本机语音服务返回 HTTP {status}"
    if _cosyvoice2_provider(cfg):
        msg = f"CosyVoice2 接口返回 HTTP {status}"
    if _qwen_tts_provider(cfg):
        msg = f"Qwen-TTS 接口返回 HTTP {status}"
    if _xfyun_provider(cfg):
        msg = f"讯飞语音接口返回 HTTP {status}"
    if detail:
        msg += f"：{detail}"
    return msg


async def _post_json(
    url: str,
    body: dict[str, Any],
    cfg: VoiceConfig,
) -> httpx.Response:
    try:
        async with httpx.AsyncClient(timeout=cfg.timeout_seconds) as client:
            resp = await client.post(url, json=body)
            resp.raise_for_status()
            return resp
    except httpx.ConnectError as e:
        raise VoiceServiceError(f"无法连接语音服务 {cfg.base_url}。") from e
    except httpx.TimeoutException as e:
        raise VoiceServiceError(
            "语音合成超时，请缩短文本或增大 voice.timeoutSeconds。"
        ) from e
    except httpx.HTTPStatusError as e:
        status = e.response.status_code if e.response is not None else 0
        text = e.response.text if e.response is not None else ""
        raise VoiceUpstreamError(_format_upstream_error(status, text, cfg)) from e
    except httpx.HTTPError as e:
        raise VoiceUpstreamError(f"调用语音服务失败: {e}") from e


async def _call_openai_speech(
    sentences: list[str],
    cfg: VoiceConfig,
) -> list[bytes]:
    url = f"{cfg.base_url.rstrip('/')}/v1/audio/speech"
    out: list[bytes] = []
    for sentence in sentences:
        body = build_openai_speech_body(sentence, cfg)
        resp = await _post_json(url, body, cfg)
        if not resp.content:
            raise VoiceUpstreamError("OpenAI 语音接口返回空内容")
        out.append(resp.content)
    return out


async def _call_xfyun_speech(
    sentences: list[str],
    cfg: VoiceConfig,
) -> list[bytes]:
    out: list[bytes] = []
    for sentence in sentences:
        parts: list[bytes] = []
        async for item in iter_xfyun_tts_events(sentence, cfg):
            if item.get("event") == "audio":
                parts.append(item["data"])
        if not parts:
            raise VoiceUpstreamError("讯飞语音接口未返回音频数据")
        out.append(b"".join(parts))
    return out


async def _call_xfyun_super_speech(
    sentences: list[str],
    cfg: VoiceConfig,
) -> list[bytes]:
    out: list[bytes] = []
    for sentence in sentences:
        parts: list[bytes] = []
        async for item in iter_xfyun_super_tts_events(sentence, cfg):
            if item.get("event") == "audio":
                parts.append(item["data"])
        if not parts:
            raise VoiceUpstreamError("讯飞超拟人语音接口未返回音频数据")
        out.append(b"".join(parts))
    return out


async def check_xfyun_websocket_reachable(cfg: VoiceConfig) -> bool:
    if websockets is None:
        return False
    try:
        url = build_xfyun_auth_url(cfg)
        async with websockets.connect(
            url,
            max_size=None,
            open_timeout=10,
            close_timeout=5,
        ):
            return True
    except Exception:
        return False


async def check_xfyun_super_websocket_reachable(cfg: VoiceConfig) -> bool:
    if websockets is None:
        return False
    try:
        url = build_xfyun_super_auth_url(cfg)
        async with websockets.connect(
            url,
            max_size=None,
            open_timeout=10,
            close_timeout=5,
        ):
            return True
    except Exception:
        return False


async def call_generate_voice(
    sentences: list[str],
    cfg: VoiceConfig,
) -> list[bytes]:
    if not sentences:
        return []

    provider = (cfg.provider or "qwen-tts").lower()
    if is_qwen_tts_realtime_provider(cfg):
        return await call_qwen_tts_realtime_speech(sentences, cfg)
    if provider in ("qwen-tts", "qwen_tts", "aliyun-qwen-tts"):
        return await call_qwen_tts_speech(sentences, cfg)
    if provider in ("cosyvoice2", "cosyvoice", "aliyun-cosyvoice2"):
        return await call_cosyvoice2_speech(sentences, cfg)
    if provider in ("xfyun-super", "xfyun_super", "spark-super-tts"):
        return await _call_xfyun_super_speech(sentences, cfg)
    if provider in ("xfyun", "spark-tts", "iflytek"):
        return await _call_xfyun_speech(sentences, cfg)
    if provider in ("openai", "openai_api", "v1"):
        return await _call_openai_speech(sentences, cfg)
    raise VoiceServiceError(f"不支持的语音 provider：{cfg.provider}")
