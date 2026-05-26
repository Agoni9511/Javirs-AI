"""按配置选择视觉 Provider 实现。"""

from __future__ import annotations

from functools import lru_cache

from app.config.settings import VisionConfig, get_vision_config
from app.services.vision.base import VisionProvider
from app.services.vision.providers.gemini import GeminiVisionProvider
from app.services.vision.providers.qwen import QwenVisionProvider

_PROVIDERS: dict[str, type[GeminiVisionProvider] | type[QwenVisionProvider]] = {
    "gemini": GeminiVisionProvider,
    "qwen": QwenVisionProvider,
    "dashscope": QwenVisionProvider,
}


def create_vision_provider(cfg: VisionConfig | None = None) -> VisionProvider:
    cfg = cfg or get_vision_config()
    key = cfg.provider.strip().lower()
    cls = _PROVIDERS.get(key)
    if cls is None:
        supported = ", ".join(sorted(_PROVIDERS))
        raise ValueError(f"未知 vision.provider: {cfg.provider}（支持: {supported}）")
    return cls(cfg)


@lru_cache
def get_cached_vision_provider() -> VisionProvider:
    return create_vision_provider()


def clear_vision_provider_cache() -> None:
    get_cached_vision_provider.cache_clear()
