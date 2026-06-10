from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.domains.perception.service import perception_service

router = APIRouter(tags=["perception"])


class PerceptionEventRequest(BaseModel):
    source: str
    kind: str
    summary: str = Field(..., min_length=1, max_length=500)
    text: str = Field(default="", max_length=4000)
    rawRef: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class PerceptionVisualEventRequest(BaseModel):
    source: str = Field(default="screen")
    rawRef: str = Field(..., min_length=1)
    focus: str = Field(default="", max_length=500)


class PerceptionRuntimeRequest(BaseModel):
    mode: str | None = None
    autoInject: bool | None = None
    captureWindowSeconds: int | None = None
    channels: dict[str, bool] | None = None


class PerceptionBridgeCompleteRequest(BaseModel):
    rawRef: str | None = None
    error: str = ""


@router.get("/perception")
def get_perception_status() -> dict[str, Any]:
    return perception_service.get_status()


@router.get("/perception/runtime")
def get_perception_runtime() -> dict[str, Any]:
    return perception_service.get_runtime().model_dump()


@router.get("/perception/events")
def get_perception_events(limit: int = 24) -> dict[str, Any]:
    events = perception_service.list_events(limit)
    return {"events": [event.model_dump() for event in events]}


@router.post("/perception/events")
def post_perception_event(body: PerceptionEventRequest) -> dict[str, Any]:
    event = perception_service.ingest_event(
        source=body.source,
        kind=body.kind,
        summary=body.summary,
        text=body.text,
        raw_ref=body.rawRef,
        metadata=body.metadata,
    )
    return {"event": event.model_dump()}


@router.post("/perception/visual-events")
async def post_perception_visual_event(body: PerceptionVisualEventRequest) -> dict[str, Any]:
    event = await perception_service.describe_and_ingest_visual_event_async(
        source=body.source,
        raw_ref=body.rawRef,
        focus=body.focus,
    )
    return {"event": event.model_dump()}


@router.put("/perception/runtime")
def put_perception_runtime(body: PerceptionRuntimeRequest) -> dict[str, Any]:
    runtime = perception_service.update_runtime(
        mode=body.mode,
        auto_inject=body.autoInject,
        capture_window_seconds=body.captureWindowSeconds,
        channels=body.channels,
    )
    return runtime.model_dump()


@router.get("/perception/desktop-bridge/next")
def get_next_desktop_bridge_request() -> dict[str, Any]:
    request = perception_service.claim_next_desktop_request()
    return {"request": request.model_dump() if request else None}


@router.post("/perception/desktop-bridge/{request_id}/complete")
async def post_complete_desktop_bridge_request(
    request_id: str,
    body: PerceptionBridgeCompleteRequest,
) -> dict[str, Any]:
    result = await perception_service.complete_desktop_request(
        request_id,
        raw_ref=body.rawRef,
        error=body.error,
    )
    return result
