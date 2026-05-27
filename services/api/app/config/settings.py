"""从 default-config.json、config.local.json、环境变量、.env 加载配置。"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field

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
    mcp: McpConfig = Field(default_factory=McpConfig)
    memory: MemoryConfig = Field(default_factory=MemoryConfig)
    wechat: WechatConfig = Field(default_factory=WechatConfig)
    task: TaskConfig = Field(default_factory=TaskConfig)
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


def get_mcp_config() -> McpConfig:
    return get_settings().mcp


def get_memory_config() -> MemoryConfig:
    return get_settings().memory


def get_wechat_config() -> WechatConfig:
    return get_settings().wechat


def get_task_config() -> TaskConfig:
    return get_settings().task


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
