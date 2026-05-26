from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

TaskStatus = Literal["pending", "running", "completed", "failed", "cancelled"]
TaskStepStatus = Literal["pending", "running", "done", "error"]


class TaskStep(BaseModel):
    id: str
    label: str
    detail: str = ""
    status: TaskStepStatus = "pending"
    tool: str | None = None
    created_at: int = Field(alias="createdAt")

    model_config = {"populate_by_name": True}


class TaskRecord(BaseModel):
    id: str
    prompt: str
    status: TaskStatus = "pending"
    steps: list[TaskStep] = Field(default_factory=list)
    reply: str = ""
    images: list[str] = Field(default_factory=list)
    thinking: list[str] = Field(default_factory=list)
    error: str | None = None
    created_at: int = Field(alias="createdAt")
    updated_at: int = Field(alias="updatedAt")

    model_config = {"populate_by_name": True}

    def to_api(self) -> dict:
        return self.model_dump(by_alias=True)
