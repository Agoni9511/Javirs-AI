from __future__ import annotations

import time
import uuid
from typing import Any
import asyncio

from app.domains.perception.models import (
    DesktopPerceptionRequest,
    PerceptionEvent,
    PerceptionBridgeAction,
    PerceptionRuntimeChannels,
    PerceptionRuntimeState,
    PerceptionSourceStatus,
)
from app.infrastructure.persistence.json.perception_event_repository import (
    JsonPerceptionEventRepository,
    perception_event_repository,
)
from app.infrastructure.persistence.json.perception_runtime_repository import (
    JsonPerceptionRuntimeRepository,
    perception_runtime_repository,
)
from app.services.vision import (
    VisionNotConfiguredError,
    VisionNotEnabledError,
    describe_image_ref,
)


class PerceptionService:
    def __init__(
        self,
        repository: JsonPerceptionEventRepository = perception_event_repository,
        runtime_repository: JsonPerceptionRuntimeRepository = perception_runtime_repository,
    ) -> None:
        self._repository = repository
        self._runtime_repository = runtime_repository
        self._desktop_requests: list[DesktopPerceptionRequest] = []
        self._desktop_futures: dict[str, asyncio.Future[dict[str, Any]]] = {}
        self._bridge_last_seen_at = 0

    def get_status(self) -> dict[str, Any]:
        events = self._repository.list_recent(12)
        runtime = self.get_runtime()
        return {
            "enabled": True,
            "summary": self._summary_for_runtime(runtime),
            "runtime": runtime.model_dump(),
            "desktopBridgeOnline": self.desktop_bridge_online(),
            "sources": [source.model_dump() for source in self._source_statuses(runtime)],
            "recentEvents": [event.model_dump() for event in events[:6]],
            "totalRecentEvents": len(events),
        }

    def get_runtime(self) -> PerceptionRuntimeState:
        return self._runtime_repository.load()

    def update_runtime(
        self,
        *,
        mode: str | None = None,
        auto_inject: bool | None = None,
        capture_window_seconds: int | None = None,
        channels: dict[str, bool] | None = None,
    ) -> PerceptionRuntimeState:
        runtime = self._runtime_repository.load()
        if mode is not None:
            runtime.mode = mode  # type: ignore[assignment]
        if auto_inject is not None:
            runtime.autoInject = auto_inject
        if capture_window_seconds is not None:
            runtime.captureWindowSeconds = max(5, min(300, capture_window_seconds))
        if channels is not None:
            runtime.channels = PerceptionRuntimeChannels.model_validate(
                {**runtime.channels.model_dump(), **channels}
            )
        return self._runtime_repository.save(runtime)

    def list_events(self, limit: int = 24) -> list[PerceptionEvent]:
        return self._repository.list_recent(limit)

    def desktop_bridge_online(self) -> bool:
        return bool(self._bridge_last_seen_at and (int(time.time() * 1000) - self._bridge_last_seen_at) < 7000)

    def mark_desktop_bridge_seen(self) -> None:
        self._bridge_last_seen_at = int(time.time() * 1000)

    def ingest_event(
        self,
        *,
        source: str,
        kind: str,
        summary: str,
        text: str = "",
        raw_ref: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> PerceptionEvent:
        event = PerceptionEvent(
            id=str(uuid.uuid4()),
            source=source,  # type: ignore[arg-type]
            kind=kind,  # type: ignore[arg-type]
            summary=summary.strip(),
            text=text.strip(),
            rawRef=raw_ref,
            metadata=dict(metadata or {}),
            createdAt=int(time.time() * 1000),
        )
        return self._repository.append(event)

    async def request_desktop_camera_capture(
        self,
        *,
        action: PerceptionBridgeAction,
        focus: str = "",
        timeout_seconds: int = 30,
    ) -> dict[str, Any]:
        request = DesktopPerceptionRequest(
            id=str(uuid.uuid4()),
            action=action,
            focus=focus.strip(),
            createdAt=int(time.time() * 1000),
        )
        loop = asyncio.get_running_loop()
        future: asyncio.Future[dict[str, Any]] = loop.create_future()
        self._desktop_requests.append(request)
        self._desktop_futures[request.id] = future
        try:
            return await asyncio.wait_for(future, timeout=max(5, min(timeout_seconds, 60)))
        finally:
            self._desktop_futures.pop(request.id, None)
            self._desktop_requests = [item for item in self._desktop_requests if item.id != request.id]

    def claim_next_desktop_request(self) -> DesktopPerceptionRequest | None:
        self.mark_desktop_bridge_seen()
        for index, request in enumerate(self._desktop_requests):
            if request.status != "pending":
                continue
            claimed = request.model_copy(
                update={
                    "status": "claimed",
                    "claimedAt": int(time.time() * 1000),
                }
            )
            self._desktop_requests[index] = claimed
            return claimed
        return None

    async def complete_desktop_request(
        self,
        request_id: str,
        *,
        raw_ref: str | None = None,
        error: str = "",
    ) -> dict[str, Any]:
        self.mark_desktop_bridge_seen()
        request = next((item for item in self._desktop_requests if item.id == request_id), None)
        if not request:
            return {"status": "missing"}

        future = self._desktop_futures.get(request_id)
        completed_at = int(time.time() * 1000)
        if error.strip():
            payload = {"status": "error", "message": error.strip()}
            updated = request.model_copy(
                update={"status": "failed", "completedAt": completed_at}
            )
        else:
            image_url = (raw_ref or "").strip()
            payload: dict[str, Any] = {"status": "ok", "imageUrl": image_url}
            if request.action == "describe_camera_scene":
                event = await self.describe_and_ingest_visual_event_async(
                    source="camera",
                    raw_ref=image_url,
                    focus=request.focus,
                )
                payload["description"] = event.text or event.summary
                payload["event"] = event.model_dump()
            else:
                event = self.ingest_event(
                    source="camera",
                    kind="image",
                    summary="助手主动抓取了一帧摄像头画面",
                    text=f"来源 {image_url}",
                    raw_ref=image_url,
                    metadata={"origin": "builtin_capture"},
                )
                payload["event"] = event.model_dump()
            updated = request.model_copy(
                update={"status": "completed", "completedAt": completed_at}
            )

        for index, item in enumerate(self._desktop_requests):
            if item.id == request_id:
                self._desktop_requests[index] = updated
                break

        if future and not future.done():
            future.set_result(payload)
        return payload

    def build_recent_context_block(self, limit: int = 4) -> str:
        if not self.should_auto_inject():
            return ""
        events = self._repository.list_recent(limit)
        if not events:
            return ""
        lines = []
        for event in events:
            line = f"- [{event.source}/{event.kind}] {event.summary}"
            if event.text:
                line += f"；提炼：{event.text}"
            lines.append(line)
        return "【最近环境感知】\n" + "\n".join(lines)

    def should_auto_inject(self) -> bool:
        runtime = self.get_runtime()
        return runtime.mode != "manual" and runtime.autoInject

    def describe_and_ingest_visual_event(
        self,
        *,
        source: str,
        raw_ref: str,
        focus: str = "",
        describe_func=describe_image_ref,
    ) -> PerceptionEvent:
        try:
            description = describe_func(raw_ref, focus=focus)
            if hasattr(description, "__await__"):
                raise TypeError("describe_func must be awaited by async caller")
        except (VisionNotEnabledError, VisionNotConfiguredError) as exc:
            description = (
                f"已捕获视觉输入 {raw_ref}，但视觉理解暂不可用：{exc}"
            )
        except Exception as exc:
            description = f"已捕获视觉输入 {raw_ref}，但自动理解失败：{exc}"

        summary = description.split("。", 1)[0].strip() or "已捕获一条视觉输入"
        return self.ingest_event(
            source=source,
            kind="image",
            summary=summary,
            text=description,
            raw_ref=raw_ref,
            metadata={"focus": focus} if focus else {},
        )

    async def describe_and_ingest_visual_event_async(
        self,
        *,
        source: str,
        raw_ref: str,
        focus: str = "",
    ) -> PerceptionEvent:
        try:
            description = await describe_image_ref(raw_ref, focus=focus)
        except (VisionNotEnabledError, VisionNotConfiguredError) as exc:
            description = (
                f"已捕获视觉输入 {raw_ref}，但视觉理解暂不可用：{exc}"
            )
        except Exception as exc:
            description = f"已捕获视觉输入 {raw_ref}，但自动理解失败：{exc}"

        summary = description.split("。", 1)[0].strip() or "已捕获一条视觉输入"
        return self.ingest_event(
            source=source,
            kind="image",
            summary=summary,
            text=description,
            raw_ref=raw_ref,
            metadata={"focus": focus} if focus else {},
        )

    def _source_statuses(self, runtime: PerceptionRuntimeState) -> list[PerceptionSourceStatus]:
        return [
            PerceptionSourceStatus(
                id="camera",
                title="摄像头",
                modality="vision",
                enabled=runtime.channels.camera,
                connected=False,
                captureMode="抓帧",
                description="用于观察现实世界或外设场景，当前阶段先接入事件流骨架。",
            ),
            PerceptionSourceStatus(
                id="screen",
                title="屏幕/窗口",
                modality="vision",
                enabled=runtime.channels.screen,
                connected=runtime.channels.screen,
                captureMode="截图",
                description="统一承接截图、窗口抓取和界面理解，适合作为桌面代理主入口。",
            ),
            PerceptionSourceStatus(
                id="upload",
                title="手动上传",
                modality="vision",
                enabled=True,
                connected=True,
                captureMode="静态文件",
                description="用户显式提供的图片、截图或文件，最稳定也最适合第一阶段验证。",
            ),
            PerceptionSourceStatus(
                id="microphone",
                title="麦克风",
                modality="audio",
                enabled=runtime.channels.microphone,
                connected=False,
                captureMode="语音转写",
                description="承接口语输入和环境语音，后续可扩展说话人分离与持续监听。",
            ),
            PerceptionSourceStatus(
                id="system_audio",
                title="系统音频",
                modality="audio",
                enabled=runtime.channels.system_audio,
                connected=False,
                captureMode="系统回采",
                description="用于会议、来电、播放器等系统扩声器内容转写与事件检测。",
            ),
        ]

    def _summary_for_runtime(self, runtime: PerceptionRuntimeState) -> str:
        if runtime.mode == "realtime":
            return "感知运行时已开启实时模式：助手会在对话前基于已启用通道采样当前环境，再继续推理。"
        if runtime.mode == "assist":
            return "感知运行时处于辅助模式：助手保留看图/听音能力，只在需要时带入最近环境摘要。"
        return "感知运行时处于手动模式：能力仍保留给助手调用，但默认不会持续采样或自动注入环境。"


perception_service = PerceptionService()
