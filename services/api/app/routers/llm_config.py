from fastapi import APIRouter

from app.config.settings import get_llm_config

router = APIRouter(tags=["config"])


@router.get("/llm")
def get_llm_public_config() -> dict:
    """返回可公开的 LLM 配置（不含 API Key）。"""
    return get_llm_config().public_dict()
