from fastapi import APIRouter

from app.config.settings import get_llm_config, get_mcp_config, get_mcp_servers, get_vision_config
from app.services.vision import vision_public_dict
from app.services.mcp_manager import mcp_manager

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    llm = get_llm_config()
    mcp_cfg = get_mcp_config()
    return {
        "status": "ok",
        "version": "0.2.0",
        "llm": {
            "enabled": llm.enabled,
            "configured": llm.is_configured,
            "model": llm.model,
            "baseUrl": llm.base_url,
        },
        "mcp": {
            "enabled": mcp_cfg.enabled,
            "configured": bool(get_mcp_servers()),
            "active": mcp_manager.has_tools(),
            "toolCount": len(mcp_manager.status().get("tools", [])),
        },
        "vision": vision_public_dict(get_vision_config()),
    }
