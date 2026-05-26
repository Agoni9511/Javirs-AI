from fastapi import APIRouter

from app.config.settings import get_mcp_config, get_mcp_servers
from app.services.mcp_manager import mcp_manager

router = APIRouter(tags=["mcp"])


@router.get("/mcp")
def get_mcp_status() -> dict:
    cfg = get_mcp_config()
    configured = list(get_mcp_servers().keys())
    st = mcp_manager.status()
    connected = st.get("connected", [])
    return {
        "enabled": cfg.enabled,
        "configured": bool(configured),
        "configuredServers": configured,
        "active": mcp_manager.has_tools(),
        **st,
        "ok": ("windows" in connected) if "windows" in configured else True,
    }
