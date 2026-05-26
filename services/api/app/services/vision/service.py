"""视觉服务门面：供 builtin 工具调用。"""

from __future__ import annotations

from app.config.settings import VisionConfig, get_vision_config
from app.services.media_store import resolve_image_ref, save_image
from app.services.vision.registry import create_vision_provider


class VisionNotEnabledError(RuntimeError):
    pass


class VisionNotConfiguredError(RuntimeError):
    pass


def _ensure_ready(cfg: VisionConfig | None = None) -> VisionConfig:
    cfg = cfg or get_vision_config()
    if not cfg.enabled:
        raise VisionNotEnabledError(
            "视觉服务已关闭。可在 resources/config.local.json 中设置 vision.enabled 为 true。"
        )
    if not cfg.is_configured:
        raise VisionNotConfiguredError(
            "尚未配置视觉 API Key。请在 config.local.json 填写 vision.apiKey，"
            "或设置环境变量 JARVIS_VISION_API_KEY、GEMINI_API_KEY、DASHSCOPE_API_KEY。"
        )
    return cfg


async def describe_image_ref(ref: str, *, focus: str = "") -> str:
    cfg = _ensure_ready()
    data, mime = resolve_image_ref(ref)
    provider = create_vision_provider(cfg)
    return await provider.describe_image(data, mime, focus=focus)


async def generate_image_from_prompt(
    prompt: str,
    *,
    aspect_ratio: str = "",
    style: str = "",
) -> tuple[str, str]:
    """生成图片并保存到 media，返回 (media_url, 说明文本)。"""
    cfg = _ensure_ready()
    provider = create_vision_provider(cfg)
    data, mime = await provider.generate_image(
        prompt,
        aspect_ratio=aspect_ratio,
        style=style,
    )
    url = save_image(data, mime)
    return url, f"已生成图片并保存：{url}"


def vision_public_dict(cfg: VisionConfig | None = None) -> dict:
    cfg = cfg or get_vision_config()
    return {
        "enabled": cfg.enabled,
        "configured": cfg.is_configured,
        "provider": cfg.provider,
        "baseUrl": cfg.base_url,
        "understandModel": cfg.understand_model,
        "generateModel": cfg.generate_model,
        "timeoutSeconds": cfg.timeout_seconds,
        "hasDescribePrompt": bool(cfg.describe_prompt.strip()),
    }
