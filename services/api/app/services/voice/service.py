"""语音合成门面：按句调用远程语音服务，落盘为 /api/media/*.mp3。"""

from __future__ import annotations

import httpx

from app.config.settings import VoiceConfig, get_voice_config
from app.services.media_store import save_audio
from app.services.voice.client import (
    call_generate_voice,
    check_xfyun_super_websocket_reachable,
    check_xfyun_websocket_reachable,
    xfyun_super_voice_configured,
    xfyun_voice_configured,
)
from app.services.voice.cosyvoice2 import (
    check_cosyvoice2_http_reachable,
    cosyvoice2_synthesis_configured,
    cosyvoice2_voice_configured,
)
from app.services.voice.exceptions import VoiceServiceError
from app.services.voice.qwen_tts import check_qwen_tts_http_reachable, qwen_tts_voice_configured
from app.services.voice.qwen_tts_realtime import (
    check_qwen_tts_realtime_reachable,
    is_qwen_tts_realtime_provider,
    qwen_tts_realtime_configured,
)
from app.services.voice.text_utils import split_sentences


class VoiceNotEnabledError(VoiceServiceError):
    pass


def _ensure_ready(cfg: VoiceConfig | None = None) -> VoiceConfig:
    cfg = cfg or get_voice_config()
    if not cfg.enabled:
        raise VoiceNotEnabledError(
            "语音输出已关闭。可在 resources/config.local.json 中设置 voice.enabled 为 true。"
        )
    return cfg


def _chunk_sentences(sentences: list[str], max_per_request: int) -> list[list[str]]:
    if max_per_request < 1:
        max_per_request = 1
    batches: list[list[str]] = []
    for i in range(0, len(sentences), max_per_request):
        batches.append(sentences[i : i + max_per_request])
    return batches


async def synthesize_message_text(
    text: str,
    *,
    cfg: VoiceConfig | None = None,
    voice_name: str | None = None,
) -> list[str]:
    """将助手正文按句合成，返回按顺序的 media URL 列表。"""
    cfg = _ensure_ready(cfg)
    sentences = split_sentences(text, max_chars=cfg.max_chars_per_sentence)
    if not sentences:
        raise VoiceServiceError("没有可朗读的文本内容。")

    urls: list[str] = []
    for batch in _chunk_sentences(sentences, cfg.max_sentences_per_request):
        mp3_parts = await call_generate_voice(batch, cfg)
        for data in mp3_parts:
            urls.append(save_audio(data))
    return urls


async def check_voice_reachable(cfg: VoiceConfig | None = None) -> bool:
    cfg = cfg or get_voice_config()
    if not cfg.enabled:
        return False
    if is_qwen_tts_realtime_provider(cfg):
        return await check_qwen_tts_realtime_reachable(cfg)
    if (cfg.provider or "").lower() in ("qwen-tts", "qwen_tts", "aliyun-qwen-tts"):
        return await check_qwen_tts_http_reachable(cfg)
    if (cfg.provider or "").lower() in ("cosyvoice2", "cosyvoice", "aliyun-cosyvoice2"):
        return await check_cosyvoice2_http_reachable(cfg)
    if (cfg.provider or "").lower() in ("xfyun-super", "xfyun_super", "spark-super-tts"):
        return await check_xfyun_super_websocket_reachable(cfg)
    if (cfg.provider or "").lower() in ("xfyun", "spark-tts", "iflytek"):
        return await check_xfyun_websocket_reachable(cfg)
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            await client.get(cfg.base_url.rstrip("/") + "/")
        return True
    except httpx.HTTPError:
        return False


async def warm_up_voice_async(cfg: VoiceConfig | None = None) -> None:
    """预热语音服务的可达性检查。"""
    await check_voice_reachable(cfg)


def voice_public_dict(cfg: VoiceConfig | None = None) -> dict:
    from app.services.voice.stream import is_stream_mode

    cfg = cfg or get_voice_config()
    return {
        "enabled": cfg.enabled,
        "provider": cfg.provider,
        "mode": cfg.mode,
        "common": cfg.common.model_dump(by_alias=True),
        "openai": cfg.openai.model_dump(by_alias=True),
        "cosyvoice2": cfg.cosyvoice2.model_dump(by_alias=True),
        "qwenTts": cfg.qwen_tts.model_dump(by_alias=True),
        "qwenTtsRealtime": cfg.qwen_tts_realtime.model_dump(by_alias=True),
        "xfyun": cfg.xfyun.model_dump(by_alias=True),
        "xfyunSuper": cfg.xfyun_super.model_dump(by_alias=True),
        "baseUrl": cfg.base_url,
        "streamUrl": cfg.base_url.rstrip("/"),
        "streamFormat": cfg.stream_format,
        "streamBufferSeconds": cfg.stream_buffer_seconds,
        "timeoutSeconds": cfg.timeout_seconds,
        "openaiVoice": cfg.openai_voice,
        "cosyvoice2Configured": cosyvoice2_voice_configured(cfg),
        "cosyvoice2SynthesisConfigured": cosyvoice2_synthesis_configured(cfg),
        "cosyvoice2ReferenceAudioId": cfg.cosyvoice2_reference_audio_id,
        "qwenTtsConfigured": qwen_tts_voice_configured(cfg),
        "qwenTtsVoice": cfg.qwen_tts_voice,
        "qwenTtsModel": cfg.qwen_tts_model,
        "qwenTtsRealtimeConfigured": qwen_tts_realtime_configured(cfg),
        "qwenTtsRealtimeModel": cfg.qwen_tts_realtime.model,
        "qwenTtsRealtimeVoice": cfg.qwen_tts_realtime.voice or cfg.qwen_tts_voice,
        "xfyunConfigured": xfyun_voice_configured(cfg),
        "xfyunVoice": cfg.xfyun_vcn,
        "xfyunSuperConfigured": xfyun_super_voice_configured(cfg),
        "xfyunSuperVoice": cfg.xfyun_super_vcn,
        "maxSentencesPerRequest": cfg.max_sentences_per_request,
        "maxCharsPerSentence": cfg.max_chars_per_sentence,
        "streamEnabled": is_stream_mode(cfg),
    }
