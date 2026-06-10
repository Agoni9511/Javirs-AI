from fastapi import APIRouter

from app.config.settings import get_debug_config
from app.observability.store import latest_trace_store

router = APIRouter(tags=["debug"])


@router.get("/debug/trace/latest")
def get_latest_trace() -> dict:
    trace = latest_trace_store.get()
    cfg = get_debug_config()
    return {
        "traceEnabled": cfg.trace_enabled,
        "trace": trace.to_dict() if trace else None,
    }
