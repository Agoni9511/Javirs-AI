"""OpenAI 兼容 LLM 调用（DeepSeek 等）。"""

from __future__ import annotations

from typing import Any

from openai import APIError, OpenAI

from app.config.settings import LlmConfig, get_llm_config

ChatTurn = dict[str, str]


def message_reasoning(msg: object) -> str:
    reasoning = getattr(msg, "reasoning_content", None)
    if reasoning:
        return str(reasoning).strip()
    return ""


def assistant_message_for_history(msg: object) -> dict[str, Any]:
    """多轮对话历史：保留 reasoning_content，供思考模式跨轮连贯。"""
    model_dump = getattr(msg, "model_dump", None)
    data: dict[str, str] = model_dump(exclude_none=True) if model_dump else {}
    reasoning = message_reasoning(msg)
    if reasoning:
        data["reasoning_content"] = reasoning
    return data


class LlmNotConfiguredError(RuntimeError):
    pass


class LlmDisabledError(RuntimeError):
    pass


def _client(cfg: LlmConfig) -> OpenAI:
    return OpenAI(
        api_key=cfg.api_key,
        base_url=cfg.base_url.rstrip("/"),
        timeout=cfg.timeout_seconds,
    )


def resolve_thinking_options(
    cfg: LlmConfig,
    thinking_enabled: bool | None = None,
    reasoning_effort: str | None = None,
) -> tuple[dict[str, Any], str | None]:
    """请求级覆盖优先，否则用配置文件。"""
    enabled = cfg.thinking_enabled if thinking_enabled is None else thinking_enabled
    extra_body: dict[str, Any] = {}
    if enabled:
        extra_body["thinking"] = {"type": "enabled"}
    effort = cfg.reasoning_effort if reasoning_effort is None else reasoning_effort
    return extra_body, effort


def apply_thinking_kwargs(
    kwargs: dict[str, Any],
    cfg: LlmConfig,
    thinking_enabled: bool | None = None,
    reasoning_effort: str | None = None,
) -> bool:
    extra_body, effort = resolve_thinking_options(cfg, thinking_enabled, reasoning_effort)
    if extra_body:
        kwargs["extra_body"] = extra_body
    if effort:
        kwargs["reasoning_effort"] = effort
    return bool(extra_body)


def _build_messages(
    turns: list[ChatTurn], system_prompt: str = ""
) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    if system_prompt.strip():
        out.append({"role": "system", "content": system_prompt.strip()})
    for t in turns:
        role = t.get("role", "")
        content = t.get("content", "")
        if role in ("user", "assistant", "system") and content:
            out.append({"role": role, "content": content})
    return out


def chat_completion(
    turns: list[ChatTurn],
    cfg: LlmConfig | None = None,
    system_prompt: str | None = None,
    thinking_enabled: bool | None = None,
    reasoning_effort: str | None = None,
) -> tuple[str, list[str]]:
    cfg = cfg or get_llm_config()

    if not cfg.enabled:
        raise LlmDisabledError("LLM 已在配置中关闭（llm.enabled = false）")
    if not cfg.is_configured:
        raise LlmNotConfiguredError(
            "未配置 API Key。请设置环境变量 JARVIS_LLM_API_KEY，"
            "或复制 resources/config.local.example.json 为 config.local.json 并填写 llm.apiKey。"
        )
    if not turns:
        raise ValueError("messages 不能为空")

    system = system_prompt if system_prompt is not None else cfg.system_prompt.strip()
    messages = _build_messages(turns, system)
    if messages[-1]["role"] != "user":
        raise ValueError("最后一条消息须为用户消息")

    client = _client(cfg)
    kwargs: dict = {
        "model": cfg.model,
        "messages": messages,
        "temperature": cfg.temperature,
    }
    if cfg.max_tokens is not None:
        kwargs["max_tokens"] = cfg.max_tokens
    if cfg.top_p is not None:
        kwargs["top_p"] = cfg.top_p

    apply_thinking_kwargs(kwargs, cfg, thinking_enabled, reasoning_effort)

    try:
        response = client.chat.completions.create(**kwargs)
    except APIError as e:
        raise RuntimeError(f"大模型请求失败: {e}") from e

    choice = response.choices[0].message
    text = (choice.content or "").strip()
    reasoning = message_reasoning(choice)
    thinking = [reasoning] if reasoning else []

    if text:
        return text, thinking
    if thinking:
        return thinking[0], []
    return "（模型未返回文本内容）", []
