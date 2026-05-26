from fastapi import APIRouter

from app.services.vision import vision_public_dict

router = APIRouter(tags=["config"])


@router.get("/vision")
def get_vision_public_config() -> dict:
    """返回可公开的视觉服务配置（不含 API Key）。"""
    return vision_public_dict()
