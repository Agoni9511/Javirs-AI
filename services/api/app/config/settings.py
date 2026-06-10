"""从 default-config.json、config.local.json、环境变量、.env 加载配置。"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.config.prompt_defaults import DEFAULT_PROMPTS

_API_ROOT = Path(__file__).resolve().parents[2]
_REPO_ROOT = _API_ROOT.parents[1]
_ENV_FILE = _API_ROOT / ".env"
_DEFAULT_CONFIG = _REPO_ROOT / "resources" / "default-config.json"
_LOCAL_CONFIG = _REPO_ROOT / "resources" / "config.local.json"
_DEFAULT_PROMPTS_FILE = _REPO_ROOT / "resources" / "default-prompts.json"
_LOCAL_PROMPTS_FILE = _REPO_ROOT / "resources" / "prompts.local.json"


class LlmConfig(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    enabled: bool = True
    provider: str = "openai-compatible"
    base_url: str = Field(default="https://api.deepseek.com", alias="baseUrl")
    model: str = "deepseek-v4-flash"
    models: list[str] = Field(
        default_factory=lambda: [
            "deepseek-v4-flash",
            "deepseek-v4-pro",
            "deepseek-chat",
            "deepseek-reasoner",
        ]
    )
    api_key: str = Field(default="", alias="apiKey")
    temperature: float = 0.7
    max_tokens: int | None = Field(default=4096, alias="maxTokens")
    top_p: float | None = Field(default=None, alias="topP")
    timeout_seconds: float = Field(default=120.0, alias="timeoutSeconds")
    system_prompt: str = Field(
        default="你是贾维斯，用户本机的个人 AI 桌面助手。",
        alias="systemPrompt",
    )
    thinking_enabled: bool = Field(default=False, alias="thinkingEnabled")
    reasoning_effort: str | None = Field(default=None, alias="reasoningEffort")

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key.strip())

    def public_dict(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "configured": self.is_configured,
            "provider": self.provider,
            "baseUrl": self.base_url,
            "model": self.model,
            "models": self.models,
            "temperature": self.temperature,
            "maxTokens": self.max_tokens,
            "topP": self.top_p,
            "timeoutSeconds": self.timeout_seconds,
            "thinkingEnabled": self.thinking_enabled,
            "reasoningEffort": self.reasoning_effort,
            "hasSystemPrompt": bool(self.system_prompt.strip()),
        }


class McpConfig(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    enabled: bool = True
    max_tool_rounds: int = Field(default=24, alias="maxToolRounds")
    builtin_enabled: bool = Field(default=True, alias="builtinEnabled")


class MemoryConfig(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    recent_rounds: int = Field(default=20, alias="recentRounds")
    optimize_every_rounds: int = Field(default=20, alias="optimizeEveryRounds")
    user_inject_max_entries: int = Field(default=15, alias="userInjectMaxEntries")
    user_inject_max_chars: int = Field(default=1500, alias="userInjectMaxChars")
    ai_inject_max_entries: int = Field(default=8, alias="aiInjectMaxEntries")
    ai_inject_max_chars: int = Field(default=800, alias="aiInjectMaxChars")
    user_store_max_entries: int = Field(default=60, alias="userStoreMaxEntries")
    ai_store_max_entries: int = Field(default=30, alias="aiStoreMaxEntries")
    episodic_enabled: bool = Field(default=True, alias="episodicEnabled")
    episodic_inject_max_entries: int = Field(default=4, alias="episodicInjectMaxEntries")
    episodic_inject_max_chars: int = Field(default=1000, alias="episodicInjectMaxChars")
    episodic_store_max_entries: int = Field(default=80, alias="episodicStoreMaxEntries")
    episodic_reflect_on_task_complete: bool = Field(
        default=True,
        alias="episodicReflectOnTaskComplete",
    )
    episodic_reflect_on_chat_complete: bool = Field(
        default=True,
        alias="episodicReflectOnChatComplete",
    )
    episodic_reflect_min_steps: int = Field(default=2, alias="episodicReflectMinSteps")


class WechatConfig(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    enabled: bool = True
    auto_reply: bool = Field(default=True, alias="autoReply")
    poll_interval_seconds: int = Field(default=15, alias="pollIntervalSeconds")
    poll_timeout_ms: int = Field(default=10000, alias="pollTimeoutMs")
    use_tools_in_reply: bool = Field(default=True, alias="useToolsInReply")


class TaskConfig(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    enabled: bool = True
    max_tool_rounds: int = Field(default=48, alias="maxToolRounds")


class DebugConfig(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    trace_enabled: bool = Field(default=True, alias="traceEnabled")


class PromptsConfig(BaseModel):
    """可配置提示词（与 llm.systemPrompt、vision.describePrompt 并列）。"""

    model_config = ConfigDict(populate_by_name=True)

    reply_style: str = Field(default="", alias="replyStyle")
    memory_conflict_hint: str = Field(default="", alias="memoryConflictHint")
    episodic_hint: str = Field(default="", alias="episodicHint")
    mcp_tools: str = Field(default="", alias="mcpTools")
    task_mode: str = Field(default="", alias="taskMode")
    attachment_hint: str = Field(default="", alias="attachmentHint")
    wechat_channel: str = Field(default="", alias="wechatChannel")
    memory_optimizer: str = Field(default="", alias="memoryOptimizer")
    episodic_reflector: str = Field(default="", alias="episodicReflector")
    chat_abort_reply: str = Field(default="", alias="chatAbortReply")
    task_abort_reply: str = Field(default="", alias="taskAbortReply")


class VoiceCommonConfig(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    base_url: str = Field(
        default="https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation",
        alias="baseUrl",
    )
    timeout_seconds: float = Field(default=300.0, alias="timeoutSeconds")
    stream_url: str = Field(default="", alias="streamUrl")
    stream_format: str = Field(default="wav", alias="streamFormat")
    stream_buffer_seconds: float = Field(
        default=3.0,
        alias="streamBufferSeconds",
    )
    split_text: bool = Field(default=False, alias="splitText")
    max_sentences_per_request: int = Field(default=20, alias="maxSentencesPerRequest")
    max_chars_per_sentence: int = Field(default=200, alias="maxCharsPerSentence")


class VoiceOpenAIConfig(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    voice: str = Field(default="default", alias="voice")


class VoiceCosyVoice2Config(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    base_url: str = Field(default="", alias="baseUrl")
    token: str = Field(default="", alias="token")
    model: str = Field(default="CosyVoice2-0.5B", alias="model")
    mode: str = Field(default="natural_language_replication", alias="mode")
    reference_audio_id: str = Field(default="", alias="referenceAudioId")
    output_format: str = Field(default="mp3", alias="outputFormat")
    sample_rate: int = Field(default=24000, alias="sampleRate")
    bit_rate: int = Field(default=128000, alias="bitRate")
    volume: float = Field(default=1.0, alias="volume")
    speed: float = Field(default=1.0, alias="speed")
    instruct: str = Field(default="", alias="instruct")


class VoiceQwenTTSConfig(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    base_url: str = Field(
        default="https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation",
        alias="baseUrl",
    )
    api_key: str = Field(default="", alias="apiKey")
    model: str = Field(default="qwen3-tts-flash", alias="model")
    voice: str = Field(default="Cherry", alias="voice")
    format: str = Field(default="wav", alias="format")
    sample_rate: int = Field(default=24000, alias="sampleRate")
    volume: float = Field(default=1.0, alias="volume")
    speed: float = Field(default=1.0, alias="speed")
    pitch: float = Field(default=1.0, alias="pitch")


class VoiceQwenTTSRealtimeConfig(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    ws_url: str = Field(
        default="wss://dashscope.aliyuncs.com/api-ws/v1/realtime",
        alias="wsUrl",
    )
    api_key: str = Field(default="", alias="apiKey")
    model: str = Field(default="qwen3-tts-flash-realtime", alias="model")
    voice: str = Field(default="", alias="voice")
    mode: str = Field(default="server_commit", alias="mode")
    language_type: str = Field(default="Chinese", alias="languageType")
    response_format: str = Field(default="pcm", alias="responseFormat")
    sample_rate: int = Field(default=24000, alias="sampleRate")
    speech_rate: float = Field(default=1.0, alias="speechRate")
    volume: int = Field(default=50, alias="volume")
    pitch_rate: float = Field(default=1.0, alias="pitchRate")
    workspace_id: str = Field(default="", alias="workspaceId")
    instructions: str = Field(default="", alias="instructions")
    optimize_instructions: bool = Field(default=False, alias="optimizeInstructions")


class VoiceXfyunConfig(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    app_id: str = Field(default="", alias="appId")
    api_key: str = Field(default="", alias="apiKey")
    api_secret: str = Field(default="", alias="apiSecret")
    vcn: str = Field(default="x4_guanshan", alias="vcn")
    aue: str = Field(default="lame", alias="aue")
    auf: str = Field(default="audio/L16;rate=16000", alias="auf")
    tte: str = Field(default="UTF8", alias="tte")
    speed: int = Field(default=50, alias="speed")
    volume: int = Field(default=50, alias="volume")
    pitch: int = Field(default=50, alias="pitch")
    reg: str = Field(default="0", alias="reg")
    rdn: str = Field(default="0", alias="rdn")


class VoiceXfyunSuperAudioConfig(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    encoding: str = Field(default="lame", alias="encoding")
    sample_rate: int = Field(default=24000, alias="sampleRate")
    channels: int = Field(default=1, alias="channels")
    bit_depth: int = Field(default=16, alias="bitDepth")
    frame_size: int = Field(default=0, alias="frameSize")


class VoiceXfyunSuperConfig(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    app_id: str = Field(default="", alias="appId")
    api_key: str = Field(default="", alias="apiKey")
    api_secret: str = Field(default="", alias="apiSecret")
    vcn: str = Field(default="x5_lingfeiyi_flow", alias="vcn")
    oral_level: str = Field(default="mid", alias="oralLevel")
    spark_assist: int = Field(default=1, alias="sparkAssist")
    stop_split: int = Field(default=0, alias="stopSplit")
    remain: int = Field(default=0, alias="remain")
    speed: int = Field(default=50, alias="speed")
    volume: int = Field(default=50, alias="volume")
    pitch: int = Field(default=50, alias="pitch")
    bgs: int = Field(default=0, alias="bgs")
    reg: int = Field(default=0, alias="reg")
    rdn: int = Field(default=0, alias="rdn")
    rhy: int = Field(default=0, alias="rhy")
    audio: VoiceXfyunSuperAudioConfig = Field(default_factory=VoiceXfyunSuperAudioConfig)


class VoiceConfig(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    enabled: bool = True
    provider: str = Field(
        default="qwen-tts",
        description=(
            "openai=/v1/audio/speech；cosyvoice2=阿里云 CosyVoice2 HTTP/SSE；"
            "qwen-tts=阿里云 Qwen-TTS HTTP/SSE；"
            "qwen-tts-realtime=阿里云 Qwen-TTS Realtime WebSocket；"
            "xfyun=讯飞在线语音合成 WebSocket；"
            "xfyun-super=讯飞超拟人语音合成 WebSocket"
        ),
    )
    common: VoiceCommonConfig = Field(default_factory=VoiceCommonConfig)
    openai: VoiceOpenAIConfig = Field(default_factory=VoiceOpenAIConfig)
    cosyvoice2: VoiceCosyVoice2Config = Field(default_factory=VoiceCosyVoice2Config)
    qwen_tts: VoiceQwenTTSConfig = Field(default_factory=VoiceQwenTTSConfig, alias="qwenTts")
    qwen_tts_realtime: VoiceQwenTTSRealtimeConfig = Field(
        default_factory=VoiceQwenTTSRealtimeConfig,
        alias="qwenTtsRealtime",
    )
    xfyun: VoiceXfyunConfig = Field(default_factory=VoiceXfyunConfig)
    xfyun_super: VoiceXfyunSuperConfig = Field(
        default_factory=VoiceXfyunSuperConfig,
        alias="xfyunSuper",
    )
    base_url: str = Field(
        default="https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation",
        alias="baseUrl",
    )
    timeout_seconds: float = Field(default=300.0, alias="timeoutSeconds")
    openai_voice: str = Field(default="default", alias="openaiVoice")
    cosyvoice2_base_url: str = Field(default="", alias="cosyvoice2BaseUrl")
    cosyvoice2_token: str = Field(default="", alias="cosyvoice2Token")
    cosyvoice2_model: str = Field(default="CosyVoice2-0.5B", alias="cosyvoice2Model")
    cosyvoice2_mode_name: str = Field(
        default="natural_language_replication",
        alias="cosyvoice2Mode",
    )
    cosyvoice2_reference_audio_id: str = Field(
        default="",
        alias="cosyvoice2ReferenceAudioId",
    )
    cosyvoice2_output_format: str = Field(default="mp3", alias="cosyvoice2OutputFormat")
    cosyvoice2_sample_rate: int = Field(default=24000, alias="cosyvoice2SampleRate")
    cosyvoice2_bit_rate: int = Field(default=128000, alias="cosyvoice2BitRate")
    cosyvoice2_volume: float = Field(default=1.0, alias="cosyvoice2Volume")
    cosyvoice2_speed: float = Field(default=1.0, alias="cosyvoice2Speed")
    cosyvoice2_instruct: str = Field(default="", alias="cosyvoice2Instruct")
    qwen_tts_base_url: str = Field(
        default="https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation",
        alias="qwenTtsBaseUrl",
    )
    qwen_tts_api_key: str = Field(default="", alias="qwenTtsApiKey")
    qwen_tts_model: str = Field(default="qwen3-tts-flash", alias="qwenTtsModel")
    qwen_tts_voice: str = Field(default="Cherry", alias="qwenTtsVoice")
    qwen_tts_format: str = Field(default="wav", alias="qwenTtsFormat")
    qwen_tts_sample_rate: int = Field(default=24000, alias="qwenTtsSampleRate")
    qwen_tts_volume: float = Field(default=1.0, alias="qwenTtsVolume")
    qwen_tts_speed: float = Field(default=1.0, alias="qwenTtsSpeed")
    qwen_tts_pitch: float = Field(default=1.0, alias="qwenTtsPitch")
    xfyun_app_id: str = Field(default="", alias="xfyunAppId")
    xfyun_api_key: str = Field(default="", alias="xfyunApiKey")
    xfyun_api_secret: str = Field(default="", alias="xfyunApiSecret")
    xfyun_vcn: str = Field(default="x4_guanshan", alias="xfyunVcn")
    xfyun_aue: str = Field(default="lame", alias="xfyunAue")
    xfyun_auf: str = Field(default="audio/L16;rate=16000", alias="xfyunAuf")
    xfyun_tte: str = Field(default="UTF8", alias="xfyunTte")
    xfyun_speed: int = Field(default=50, alias="xfyunSpeed")
    xfyun_volume: int = Field(default=50, alias="xfyunVolume")
    xfyun_pitch: int = Field(default=50, alias="xfyunPitch")
    xfyun_reg: str = Field(default="0", alias="xfyunReg")
    xfyun_rdn: str = Field(default="0", alias="xfyunRdn")
    xfyun_super_app_id: str = Field(default="", alias="xfyunSuperAppId")
    xfyun_super_api_key: str = Field(default="", alias="xfyunSuperApiKey")
    xfyun_super_api_secret: str = Field(default="", alias="xfyunSuperApiSecret")
    xfyun_super_vcn: str = Field(default="x5_lingfeiyi_flow", alias="xfyunSuperVcn")
    xfyun_super_oral_level: str = Field(default="mid", alias="xfyunSuperOralLevel")
    xfyun_super_spark_assist: int = Field(default=1, alias="xfyunSuperSparkAssist")
    xfyun_super_stop_split: int = Field(default=0, alias="xfyunSuperStopSplit")
    xfyun_super_remain: int = Field(default=0, alias="xfyunSuperRemain")
    xfyun_super_speed: int = Field(default=50, alias="xfyunSuperSpeed")
    xfyun_super_volume: int = Field(default=50, alias="xfyunSuperVolume")
    xfyun_super_pitch: int = Field(default=50, alias="xfyunSuperPitch")
    xfyun_super_bgs: int = Field(default=0, alias="xfyunSuperBgs")
    xfyun_super_reg: int = Field(default=0, alias="xfyunSuperReg")
    xfyun_super_rdn: int = Field(default=0, alias="xfyunSuperRdn")
    xfyun_super_rhy: int = Field(default=0, alias="xfyunSuperRhy")
    xfyun_super_audio_encoding: str = Field(
        default="lame",
        alias="xfyunSuperAudioEncoding",
    )
    xfyun_super_audio_sample_rate: int = Field(
        default=24000,
        alias="xfyunSuperAudioSampleRate",
    )
    xfyun_super_audio_channels: int = Field(
        default=1,
        alias="xfyunSuperAudioChannels",
    )
    xfyun_super_audio_bit_depth: int = Field(
        default=16,
        alias="xfyunSuperAudioBitDepth",
    )
    xfyun_super_audio_frame_size: int = Field(
        default=0,
        alias="xfyunSuperAudioFrameSize",
    )
    mode: str = Field(
        default="stream",
        description="stream=WebSocket 流式；batch=zip 批量",
    )
    stream_url: str = Field(default="", alias="streamUrl")
    stream_format: str = Field(default="wav", alias="streamFormat")
    stream_buffer_seconds: float = Field(
        default=3.0,
        description="流式播放前预缓冲秒数，减轻块间卡顿",
        alias="streamBufferSeconds",
    )
    split_text: bool = Field(default=False, alias="splitText")
    max_sentences_per_request: int = Field(default=20, alias="maxSentencesPerRequest")
    max_chars_per_sentence: int = Field(default=200, alias="maxCharsPerSentence")

    @model_validator(mode="before")
    @classmethod
    def _flatten_nested_sections(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data

        merged = dict(data)
        common = merged.get("common")
        if isinstance(common, dict):
            mapping = {
                "baseUrl": "baseUrl",
                "timeoutSeconds": "timeoutSeconds",
                "streamUrl": "streamUrl",
                "streamFormat": "streamFormat",
                "streamBufferSeconds": "streamBufferSeconds",
                "splitText": "splitText",
                "maxSentencesPerRequest": "maxSentencesPerRequest",
                "maxCharsPerSentence": "maxCharsPerSentence",
            }
            for nested_key, flat_key in mapping.items():
                if flat_key not in merged and nested_key in common:
                    merged[flat_key] = common[nested_key]

        openai = merged.get("openai")
        if isinstance(openai, dict) and "openaiVoice" not in merged and "voice" in openai:
            merged["openaiVoice"] = openai["voice"]

        cosyvoice2 = merged.get("cosyvoice2")
        if isinstance(cosyvoice2, dict):
            mapping = {
                "baseUrl": "cosyvoice2BaseUrl",
                "token": "cosyvoice2Token",
                "model": "cosyvoice2Model",
                "mode": "cosyvoice2Mode",
                "referenceAudioId": "cosyvoice2ReferenceAudioId",
                "outputFormat": "cosyvoice2OutputFormat",
                "sampleRate": "cosyvoice2SampleRate",
                "bitRate": "cosyvoice2BitRate",
                "volume": "cosyvoice2Volume",
                "speed": "cosyvoice2Speed",
                "instruct": "cosyvoice2Instruct",
            }
            for nested_key, flat_key in mapping.items():
                if flat_key not in merged and nested_key in cosyvoice2:
                    merged[flat_key] = cosyvoice2[nested_key]

            if "baseUrl" not in merged and "baseUrl" in cosyvoice2:
                merged["baseUrl"] = cosyvoice2["baseUrl"]

        qwen_tts = merged.get("qwenTts")
        if isinstance(qwen_tts, dict):
            mapping = {
                "baseUrl": "qwenTtsBaseUrl",
                "apiKey": "qwenTtsApiKey",
                "model": "qwenTtsModel",
                "voice": "qwenTtsVoice",
                "format": "qwenTtsFormat",
                "sampleRate": "qwenTtsSampleRate",
                "volume": "qwenTtsVolume",
                "speed": "qwenTtsSpeed",
                "pitch": "qwenTtsPitch",
            }
            for nested_key, flat_key in mapping.items():
                if flat_key not in merged and nested_key in qwen_tts:
                    merged[flat_key] = qwen_tts[nested_key]

        xfyun = merged.get("xfyun")
        if isinstance(xfyun, dict):
            mapping = {
                "appId": "xfyunAppId",
                "apiKey": "xfyunApiKey",
                "apiSecret": "xfyunApiSecret",
                "vcn": "xfyunVcn",
                "aue": "xfyunAue",
                "auf": "xfyunAuf",
                "tte": "xfyunTte",
                "speed": "xfyunSpeed",
                "volume": "xfyunVolume",
                "pitch": "xfyunPitch",
                "reg": "xfyunReg",
                "rdn": "xfyunRdn",
            }
            for nested_key, flat_key in mapping.items():
                if flat_key not in merged and nested_key in xfyun:
                    merged[flat_key] = xfyun[nested_key]

        xfyun_super = merged.get("xfyunSuper")
        if isinstance(xfyun_super, dict):
            mapping = {
                "appId": "xfyunSuperAppId",
                "apiKey": "xfyunSuperApiKey",
                "apiSecret": "xfyunSuperApiSecret",
                "vcn": "xfyunSuperVcn",
                "oralLevel": "xfyunSuperOralLevel",
                "sparkAssist": "xfyunSuperSparkAssist",
                "stopSplit": "xfyunSuperStopSplit",
                "remain": "xfyunSuperRemain",
                "speed": "xfyunSuperSpeed",
                "volume": "xfyunSuperVolume",
                "pitch": "xfyunSuperPitch",
                "bgs": "xfyunSuperBgs",
                "reg": "xfyunSuperReg",
                "rdn": "xfyunSuperRdn",
                "rhy": "xfyunSuperRhy",
            }
            for nested_key, flat_key in mapping.items():
                if flat_key not in merged and nested_key in xfyun_super:
                    merged[flat_key] = xfyun_super[nested_key]

            audio = xfyun_super.get("audio")
            if isinstance(audio, dict):
                audio_mapping = {
                    "encoding": "xfyunSuperAudioEncoding",
                    "sampleRate": "xfyunSuperAudioSampleRate",
                    "channels": "xfyunSuperAudioChannels",
                    "bitDepth": "xfyunSuperAudioBitDepth",
                    "frameSize": "xfyunSuperAudioFrameSize",
                }
                for nested_key, flat_key in audio_mapping.items():
                    if flat_key not in merged and nested_key in audio:
                        merged[flat_key] = audio[nested_key]

        return merged

    @model_validator(mode="after")
    def _sync_nested_sections(self) -> "VoiceConfig":
        self.common = VoiceCommonConfig.model_validate(
            {
                "baseUrl": self.base_url,
                "timeoutSeconds": self.timeout_seconds,
                "streamUrl": self.stream_url,
                "streamFormat": self.stream_format,
                "streamBufferSeconds": self.stream_buffer_seconds,
                "splitText": self.split_text,
                "maxSentencesPerRequest": self.max_sentences_per_request,
                "maxCharsPerSentence": self.max_chars_per_sentence,
            }
        )
        self.openai = VoiceOpenAIConfig.model_validate({"voice": self.openai_voice})
        self.cosyvoice2 = VoiceCosyVoice2Config.model_validate(
            {
                "baseUrl": self.cosyvoice2_base_url or self.base_url,
                "token": self.cosyvoice2_token,
                "model": self.cosyvoice2_model,
                "mode": self.cosyvoice2_mode_name,
                "referenceAudioId": self.cosyvoice2_reference_audio_id,
                "outputFormat": self.cosyvoice2_output_format,
                "sampleRate": self.cosyvoice2_sample_rate,
                "bitRate": self.cosyvoice2_bit_rate,
                "volume": self.cosyvoice2_volume,
                "speed": self.cosyvoice2_speed,
                "instruct": self.cosyvoice2_instruct,
            }
        )
        self.qwen_tts = VoiceQwenTTSConfig.model_validate(
            {
                "baseUrl": self.qwen_tts_base_url,
                "apiKey": self.qwen_tts_api_key,
                "model": self.qwen_tts_model,
                "voice": self.qwen_tts_voice,
                "format": self.qwen_tts_format,
                "sampleRate": self.qwen_tts_sample_rate,
                "volume": self.qwen_tts_volume,
                "speed": self.qwen_tts_speed,
                "pitch": self.qwen_tts_pitch,
            }
        )
        if not (self.qwen_tts_realtime.voice or "").strip():
            self.qwen_tts_realtime.voice = self.qwen_tts_voice
        if not (self.qwen_tts_realtime.api_key or "").strip():
            self.qwen_tts_realtime.api_key = self.qwen_tts_api_key
        self.xfyun = VoiceXfyunConfig.model_validate(
            {
                "appId": self.xfyun_app_id,
                "apiKey": self.xfyun_api_key,
                "apiSecret": self.xfyun_api_secret,
                "vcn": self.xfyun_vcn,
                "aue": self.xfyun_aue,
                "auf": self.xfyun_auf,
                "tte": self.xfyun_tte,
                "speed": self.xfyun_speed,
                "volume": self.xfyun_volume,
                "pitch": self.xfyun_pitch,
                "reg": self.xfyun_reg,
                "rdn": self.xfyun_rdn,
            }
        )
        self.xfyun_super = VoiceXfyunSuperConfig.model_validate(
            {
                "appId": self.xfyun_super_app_id,
                "apiKey": self.xfyun_super_api_key,
                "apiSecret": self.xfyun_super_api_secret,
                "vcn": self.xfyun_super_vcn,
                "oralLevel": self.xfyun_super_oral_level,
                "sparkAssist": self.xfyun_super_spark_assist,
                "stopSplit": self.xfyun_super_stop_split,
                "remain": self.xfyun_super_remain,
                "speed": self.xfyun_super_speed,
                "volume": self.xfyun_super_volume,
                "pitch": self.xfyun_super_pitch,
                "bgs": self.xfyun_super_bgs,
                "reg": self.xfyun_super_reg,
                "rdn": self.xfyun_super_rdn,
                "rhy": self.xfyun_super_rhy,
                "audio": {
                    "encoding": self.xfyun_super_audio_encoding,
                    "sampleRate": self.xfyun_super_audio_sample_rate,
                    "channels": self.xfyun_super_audio_channels,
                    "bitDepth": self.xfyun_super_audio_bit_depth,
                    "frameSize": self.xfyun_super_audio_frame_size,
                },
            }
        )
        return self


class VisionConfig(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    enabled: bool = True
    provider: str = "gemini"
    base_url: str = Field(
        default="https://generativelanguage.googleapis.com/v1beta/openai/",
        alias="baseUrl",
    )
    api_key: str = Field(default="", alias="apiKey")
    understand_model: str = Field(default="gemini-2.5-flash", alias="understandModel")
    generate_model: str = Field(
        default="gemini-2.5-flash-image",
        alias="generateModel",
    )
    timeout_seconds: float = Field(default=120.0, alias="timeoutSeconds")
    describe_prompt: str = Field(
        default=(
            "用中文客观描述图片内容。侧重界面布局、可见文字、按钮与可交互元素；"
            "不要编造图中不存在的内容。"
        ),
        alias="describePrompt",
    )
    native_api_base: str = Field(
        default="https://generativelanguage.googleapis.com/v1beta",
        alias="nativeApiBase",
    )

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key.strip())


class AppSettings(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    display_name: str = Field(default="贾维斯", alias="displayName")
    llm: LlmConfig = Field(default_factory=LlmConfig)
    vision: VisionConfig = Field(default_factory=VisionConfig)
    voice: VoiceConfig = Field(default_factory=VoiceConfig)
    mcp: McpConfig = Field(default_factory=McpConfig)
    memory: MemoryConfig = Field(default_factory=MemoryConfig)
    wechat: WechatConfig = Field(default_factory=WechatConfig)
    task: TaskConfig = Field(default_factory=TaskConfig)
    debug: DebugConfig = Field(default_factory=DebugConfig)
    prompts: PromptsConfig = Field(default_factory=PromptsConfig)
    mcp_servers: dict[str, dict[str, Any]] = Field(
        default_factory=dict, alias="mcpServers"
    )


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    for key, value in override.items():
        if key in base and isinstance(base[key], dict) and isinstance(value, dict):
            _deep_merge(base[key], value)
        else:
            base[key] = value
    return base


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _string_prompt_dict(raw: Any) -> dict[str, str]:
    if not isinstance(raw, dict):
        return {}
    return {
        k: v
        for k, v in raw.items()
        if isinstance(k, str) and isinstance(v, str) and not k.startswith("_")
    }


def _load_prompts_json(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    return _string_prompt_dict(_load_json(path))


def _merge_prompts(data: dict[str, Any]) -> None:
    """合并提示词，优先级从低到高：
    1. prompt_defaults.DEFAULT_PROMPTS（代码兜底）
    2. resources/default-prompts.json（仓库默认，提示词工程主文件）
    3. default-config.json / config.local.json 的 prompts 段
    4. resources/prompts.local.json（本地专用，不提交 git）
    """
    merged: dict[str, str] = dict(DEFAULT_PROMPTS)
    merged.update(_load_prompts_json(_DEFAULT_PROMPTS_FILE))
    merged.update(_string_prompt_dict(data.get("prompts")))
    merged.update(_load_prompts_json(_LOCAL_PROMPTS_FILE))
    data["prompts"] = merged


def _apply_env(data: dict[str, Any]) -> None:
    llm = data.setdefault("llm", {})

    key = os.getenv("JARVIS_LLM_API_KEY") or os.getenv("DEEPSEEK_API_KEY")
    if key:
        llm["apiKey"] = key

    mapping = {
        "JARVIS_LLM_MODEL": ("model", str),
        "JARVIS_LLM_BASE_URL": ("baseUrl", str),
        "JARVIS_LLM_ENABLED": ("enabled", lambda v: v.lower() in ("1", "true", "yes")),
        "JARVIS_LLM_TEMPERATURE": ("temperature", float),
        "JARVIS_LLM_MAX_TOKENS": ("maxTokens", int),
        "JARVIS_LLM_TOP_P": ("topP", float),
        "JARVIS_LLM_TIMEOUT_SECONDS": ("timeoutSeconds", float),
        "JARVIS_LLM_SYSTEM_PROMPT": ("systemPrompt", str),
        "JARVIS_LLM_THINKING_ENABLED": (
            "thinkingEnabled",
            lambda v: v.lower() in ("1", "true", "yes"),
        ),
        "JARVIS_LLM_REASONING_EFFORT": ("reasoningEffort", str),
    }
    for env_name, (field, cast) in mapping.items():
        raw = os.getenv(env_name)
        if raw is not None and raw != "":
            llm[field] = cast(raw)

    vision = data.setdefault("vision", {})
    vkey = (
        os.getenv("JARVIS_VISION_API_KEY")
        or os.getenv("GEMINI_API_KEY")
        or os.getenv("DASHSCOPE_API_KEY")
    )
    if vkey:
        vision["apiKey"] = vkey
    vision_mapping = {
        "JARVIS_VISION_ENABLED": ("enabled", lambda v: v.lower() in ("1", "true", "yes")),
        "JARVIS_VISION_PROVIDER": ("provider", str),
        "JARVIS_VISION_BASE_URL": ("baseUrl", str),
        "JARVIS_VISION_UNDERSTAND_MODEL": ("understandModel", str),
        "JARVIS_VISION_GENERATE_MODEL": ("generateModel", str),
    }
    for env_name, (field, cast) in vision_mapping.items():
        raw = os.getenv(env_name)
        if raw is not None and raw != "":
            vision[field] = cast(raw)

    voice = data.setdefault("voice", {})
    voice_mapping = {
        "JARVIS_VOICE_ENABLED": ("enabled", lambda v: v.lower() in ("1", "true", "yes")),
        "JARVIS_VOICE_PROVIDER": ("provider", str),
        "JARVIS_VOICE_BASE_URL": ("baseUrl", str),
        "JARVIS_VOICE_TIMEOUT_SECONDS": ("timeoutSeconds", float),
        "JARVIS_VOICE_MODE": ("mode", str),
        "JARVIS_VOICE_STREAM_URL": ("streamUrl", str),
        "JARVIS_VOICE_COSYVOICE2_BASE_URL": ("cosyvoice2BaseUrl", str),
        "JARVIS_VOICE_COSYVOICE2_TOKEN": ("cosyvoice2Token", str),
        "JARVIS_VOICE_COSYVOICE2_MODEL": ("cosyvoice2Model", str),
        "JARVIS_VOICE_COSYVOICE2_MODE": ("cosyvoice2Mode", str),
        "JARVIS_VOICE_COSYVOICE2_REFERENCE_AUDIO_ID": ("cosyvoice2ReferenceAudioId", str),
        "JARVIS_VOICE_COSYVOICE2_OUTPUT_FORMAT": ("cosyvoice2OutputFormat", str),
        "JARVIS_VOICE_COSYVOICE2_SAMPLE_RATE": ("cosyvoice2SampleRate", int),
        "JARVIS_VOICE_COSYVOICE2_BIT_RATE": ("cosyvoice2BitRate", int),
        "JARVIS_VOICE_COSYVOICE2_VOLUME": ("cosyvoice2Volume", float),
        "JARVIS_VOICE_COSYVOICE2_SPEED": ("cosyvoice2Speed", float),
        "JARVIS_VOICE_COSYVOICE2_INSTRUCT": ("cosyvoice2Instruct", str),
        "JARVIS_VOICE_QWEN_TTS_BASE_URL": ("qwenTtsBaseUrl", str),
        "JARVIS_VOICE_QWEN_TTS_API_KEY": ("qwenTtsApiKey", str),
        "JARVIS_VOICE_QWEN_TTS_MODEL": ("qwenTtsModel", str),
        "JARVIS_VOICE_QWEN_TTS_VOICE": ("qwenTtsVoice", str),
        "JARVIS_VOICE_QWEN_TTS_FORMAT": ("qwenTtsFormat", str),
        "JARVIS_VOICE_QWEN_TTS_SAMPLE_RATE": ("qwenTtsSampleRate", int),
        "JARVIS_VOICE_QWEN_TTS_VOLUME": ("qwenTtsVolume", float),
        "JARVIS_VOICE_QWEN_TTS_SPEED": ("qwenTtsSpeed", float),
        "JARVIS_VOICE_QWEN_TTS_PITCH": ("qwenTtsPitch", float),
        "JARVIS_VOICE_XFYUN_APP_ID": ("xfyunAppId", str),
        "JARVIS_VOICE_XFYUN_API_KEY": ("xfyunApiKey", str),
        "JARVIS_VOICE_XFYUN_API_SECRET": ("xfyunApiSecret", str),
        "JARVIS_VOICE_XFYUN_VCN": ("xfyunVcn", str),
        "JARVIS_VOICE_XFYUN_AUE": ("xfyunAue", str),
        "JARVIS_VOICE_XFYUN_AUF": ("xfyunAuf", str),
        "JARVIS_VOICE_XFYUN_TTE": ("xfyunTte", str),
        "JARVIS_VOICE_XFYUN_SPEED": ("xfyunSpeed", int),
        "JARVIS_VOICE_XFYUN_VOLUME": ("xfyunVolume", int),
        "JARVIS_VOICE_XFYUN_PITCH": ("xfyunPitch", int),
        "JARVIS_VOICE_XFYUN_REG": ("xfyunReg", str),
        "JARVIS_VOICE_XFYUN_RDN": ("xfyunRdn", str),
        "JARVIS_VOICE_XFYUN_SUPER_APP_ID": ("xfyunSuperAppId", str),
        "JARVIS_VOICE_XFYUN_SUPER_API_KEY": ("xfyunSuperApiKey", str),
        "JARVIS_VOICE_XFYUN_SUPER_API_SECRET": ("xfyunSuperApiSecret", str),
        "JARVIS_VOICE_XFYUN_SUPER_VCN": ("xfyunSuperVcn", str),
        "JARVIS_VOICE_XFYUN_SUPER_ORAL_LEVEL": ("xfyunSuperOralLevel", str),
        "JARVIS_VOICE_XFYUN_SUPER_SPARK_ASSIST": ("xfyunSuperSparkAssist", int),
        "JARVIS_VOICE_XFYUN_SUPER_STOP_SPLIT": ("xfyunSuperStopSplit", int),
        "JARVIS_VOICE_XFYUN_SUPER_REMAIN": ("xfyunSuperRemain", int),
        "JARVIS_VOICE_XFYUN_SUPER_SPEED": ("xfyunSuperSpeed", int),
        "JARVIS_VOICE_XFYUN_SUPER_VOLUME": ("xfyunSuperVolume", int),
        "JARVIS_VOICE_XFYUN_SUPER_PITCH": ("xfyunSuperPitch", int),
        "JARVIS_VOICE_XFYUN_SUPER_BGS": ("xfyunSuperBgs", int),
        "JARVIS_VOICE_XFYUN_SUPER_REG": ("xfyunSuperReg", int),
        "JARVIS_VOICE_XFYUN_SUPER_RDN": ("xfyunSuperRdn", int),
        "JARVIS_VOICE_XFYUN_SUPER_RHY": ("xfyunSuperRhy", int),
        "JARVIS_VOICE_XFYUN_SUPER_AUDIO_ENCODING": ("xfyunSuperAudioEncoding", str),
        "JARVIS_VOICE_XFYUN_SUPER_AUDIO_SAMPLE_RATE": ("xfyunSuperAudioSampleRate", int),
        "JARVIS_VOICE_XFYUN_SUPER_AUDIO_CHANNELS": ("xfyunSuperAudioChannels", int),
        "JARVIS_VOICE_XFYUN_SUPER_AUDIO_BIT_DEPTH": ("xfyunSuperAudioBitDepth", int),
        "JARVIS_VOICE_XFYUN_SUPER_AUDIO_FRAME_SIZE": ("xfyunSuperAudioFrameSize", int),
    }
    for env_name, (field, cast) in voice_mapping.items():
        raw = os.getenv(env_name)
        if raw is not None and raw != "":
            voice[field] = cast(raw)


@lru_cache
def get_settings() -> AppSettings:
    load_dotenv(_ENV_FILE)

    if not _DEFAULT_CONFIG.is_file():
        raise FileNotFoundError(f"缺少默认配置: {_DEFAULT_CONFIG}")

    data = _load_json(_DEFAULT_CONFIG)
    if _LOCAL_CONFIG.is_file():
        _deep_merge(data, _load_json(_LOCAL_CONFIG))

    _merge_prompts(data)
    _apply_env(data)
    return AppSettings.model_validate(data)


def get_llm_config() -> LlmConfig:
    return get_settings().llm


def get_vision_config() -> VisionConfig:
    return get_settings().vision


def get_voice_config() -> VoiceConfig:
    return get_settings().voice


def get_mcp_config() -> McpConfig:
    return get_settings().mcp


def get_memory_config() -> MemoryConfig:
    return get_settings().memory


def get_wechat_config() -> WechatConfig:
    return get_settings().wechat


def get_task_config() -> TaskConfig:
    return get_settings().task


def get_debug_config() -> DebugConfig:
    return get_settings().debug


def get_prompts_config() -> PromptsConfig:
    return get_settings().prompts


def get_mcp_servers() -> dict[str, dict[str, Any]]:
    return get_settings().mcp_servers


def reload_settings() -> AppSettings:
    get_settings.cache_clear()
    try:
        from app.services.vision.registry import clear_vision_provider_cache

        clear_vision_provider_cache()
    except ImportError:
        pass
    return get_settings()
