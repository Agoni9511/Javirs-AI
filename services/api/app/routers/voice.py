import json

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.services.voice import (
    VoiceNotEnabledError,
    check_voice_reachable,
    synthesize_message_text,
    voice_public_dict,
)
from app.config.settings import get_voice_config
from app.services.config_store import update_local_config
from app.services.voice.cosyvoice2 import (
    delete_cosyvoice2_reference_audio,
    list_cosyvoice2_reference_audios,
    upload_cosyvoice2_reference_audio,
)
from app.services.voice.exceptions import VoiceServiceError, VoiceUpstreamError
from app.services.voice.stream import is_stream_mode, iter_voice_sse

router = APIRouter(tags=["voice"])

_MAX_REFERENCE_AUDIO_BYTES = 20 * 1024 * 1024


class SynthesizeRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=50000)
    voice: str | None = Field(default=None, max_length=64)


class SynthesizeResponse(BaseModel):
    segments: list[str]


class UpdateCosyVoice2ConfigRequest(BaseModel):
    referenceAudioId: str | None = Field(default=None, max_length=128)
    setAsCurrentProvider: bool = False


@router.get("/voice")
async def get_voice_public_config(check_reachable: bool = False) -> dict:
    """可公开的语音配置与连通性（不含密钥原文）。"""
    info = voice_public_dict()
    info["reachabilityChecked"] = check_reachable
    info["reachable"] = None
    if check_reachable:
        info["reachable"] = await check_voice_reachable()
    return info


@router.get("/voice/cosyvoice2/reference-audios")
async def get_cosyvoice2_reference_audios() -> dict[str, list[dict]]:
    try:
        items = await list_cosyvoice2_reference_audios(get_voice_config())
    except VoiceServiceError as e:
        raise HTTPException(400, str(e)) from e
    except VoiceUpstreamError as e:
        raise HTTPException(502, str(e)) from e
    return {"items": items}


@router.post("/voice/cosyvoice2/reference-audios")
async def create_cosyvoice2_reference_audio(
    file: UploadFile = File(...),
    text: str = Form(...),
    set_default: bool = Form(False),
    set_as_current_provider: bool = Form(False),
) -> dict[str, object]:
    raw = await file.read()
    if not raw:
        raise HTTPException(400, "空文件")
    if len(raw) > _MAX_REFERENCE_AUDIO_BYTES:
        raise HTTPException(400, "参考音频不能超过 20MB")
    sample_text = text.strip()
    if not sample_text:
        raise HTTPException(400, "请填写参考音频对应文本")

    try:
        item = await upload_cosyvoice2_reference_audio(
            get_voice_config(),
            filename=file.filename or "reference.wav",
            content=raw,
            text=sample_text,
        )
    except VoiceServiceError as e:
        raise HTTPException(400, str(e)) from e
    except VoiceUpstreamError as e:
        raise HTTPException(502, str(e)) from e

    config_updated = False
    if set_default:
        patch: dict[str, object] = {
            "voice": {
                "cosyvoice2": {
                    "referenceAudioId": item["id"],
                }
            }
        }
        if set_as_current_provider:
            patch["voice"]["provider"] = "cosyvoice2"  # type: ignore[index]
        update_local_config(patch)
        config_updated = True

    return {
        "item": item,
        "configUpdated": config_updated,
    }


@router.put("/voice/cosyvoice2/config")
async def update_cosyvoice2_config(req: UpdateCosyVoice2ConfigRequest) -> dict[str, object]:
    voice_patch: dict[str, object] = {"cosyvoice2": {}}
    if req.referenceAudioId is not None:
        voice_patch["cosyvoice2"]["referenceAudioId"] = req.referenceAudioId.strip()  # type: ignore[index]
    if req.setAsCurrentProvider:
        voice_patch["provider"] = "cosyvoice2"
    update_local_config({"voice": voice_patch})
    return {"ok": True, "voice": voice_public_dict()}


@router.delete("/voice/cosyvoice2/reference-audios/{reference_audio_id}")
async def remove_cosyvoice2_reference_audio(reference_audio_id: str) -> dict[str, bool]:
    reference_audio_id = reference_audio_id.strip()
    if not reference_audio_id:
        raise HTTPException(400, "缺少 referenceAudioId")
    try:
        await delete_cosyvoice2_reference_audio(get_voice_config(), reference_audio_id)
    except VoiceServiceError as e:
        raise HTTPException(400, str(e)) from e
    except VoiceUpstreamError as e:
        raise HTTPException(502, str(e)) from e
    return {"ok": True}


@router.post("/voice/synthesize", response_model=SynthesizeResponse)
async def synthesize_voice(req: SynthesizeRequest) -> SynthesizeResponse:
    """批量模式：按句合成 mp3 zip，返回 media URL 列表。"""
    try:
        urls = await synthesize_message_text(req.text.strip(), voice_name=req.voice)
    except VoiceNotEnabledError as e:
        raise HTTPException(503, str(e)) from e
    except VoiceServiceError as e:
        raise HTTPException(502, str(e)) from e
    except VoiceUpstreamError as e:
        raise HTTPException(502, str(e)) from e
    return SynthesizeResponse(segments=urls)


@router.post("/voice/synthesize/stream")
async def synthesize_voice_stream(req: SynthesizeRequest) -> StreamingResponse:
    """流式：远程语音 provider → SSE，前端收到首块即可播放。"""
    if not is_stream_mode():
        raise HTTPException(
            400,
            '当前 voice.mode 不是 stream。请在 config.local.json 设置 "mode": "stream"。',
        )

    text = req.text.strip()
    if not text:
        raise HTTPException(400, "没有可朗读的文本")

    async def body():
        try:
            async for chunk in iter_voice_sse(text):
                yield chunk
        except (VoiceNotEnabledError, VoiceServiceError, VoiceUpstreamError) as e:
            payload = json.dumps({"message": str(e)}, ensure_ascii=False)
            yield f"event: error\ndata: {payload}\n\n"

    return StreamingResponse(
        body(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
