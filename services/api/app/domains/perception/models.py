from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


PerceptionSource = Literal["camera", "screen", "upload", "microphone", "system_audio"]
PerceptionKind = Literal["image", "ui", "ocr", "speech", "audio_event", "summary"]
PerceptionMode = Literal["manual", "assist", "realtime"]
PerceptionBridgeAction = Literal["capture_camera_frame", "describe_camera_scene"]


class PerceptionEvent(BaseModel):
    id: str
    source: PerceptionSource
    kind: PerceptionKind
    summary: str
    text: str = ""
    rawRef: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    createdAt: int


class PerceptionSourceStatus(BaseModel):
    id: PerceptionSource
    title: str
    modality: Literal["vision", "audio"]
    enabled: bool
    connected: bool
    captureMode: str
    description: str


class PerceptionRuntimeChannels(BaseModel):
    screen: bool = False
    camera: bool = False
    microphone: bool = False
    system_audio: bool = False


class PerceptionRuntimeState(BaseModel):
    mode: PerceptionMode = "manual"
    autoInject: bool = False
    captureWindowSeconds: int = 30
    channels: PerceptionRuntimeChannels = Field(default_factory=PerceptionRuntimeChannels)
    updatedAt: int = 0


class DesktopPerceptionRequest(BaseModel):
    id: str
    action: PerceptionBridgeAction
    focus: str = ""
    status: Literal["pending", "claimed", "completed", "failed"] = "pending"
    createdAt: int
    claimedAt: int | None = None
    completedAt: int | None = None


class PerceptionEventFile(BaseModel):
    version: int = 1
    events: list[PerceptionEvent] = Field(default_factory=list)
