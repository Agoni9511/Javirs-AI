from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.config.settings import get_task_config
from app.services.task.task_runner import schedule_task
from app.services.task.task_store import task_store

router = APIRouter(tags=["tasks"])


class CreateTaskRequest(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=8000)
    thinking_enabled: bool | None = Field(default=None, alias="thinkingEnabled")

    model_config = {"populate_by_name": True}


class CreateTaskResponse(BaseModel):
    taskId: str
    status: str


@router.post("/tasks", response_model=CreateTaskResponse)
async def create_task(body: CreateTaskRequest) -> CreateTaskResponse:
    if not get_task_config().enabled:
        raise HTTPException(400, "任务模式未启用")
    task = task_store.create(body.prompt.strip())
    schedule_task(task.id, body.prompt.strip(), body.thinking_enabled)
    return CreateTaskResponse(taskId=task.id, status=task.status)


@router.get("/tasks/{task_id}")
def get_task(task_id: str) -> dict:
    task = task_store.get(task_id)
    if not task:
        raise HTTPException(404, "任务不存在")
    return task.to_api()


class CancelTaskResponse(BaseModel):
    taskId: str
    status: str
    cancelled: bool


@router.post("/tasks/{task_id}/cancel", response_model=CancelTaskResponse)
def cancel_task(task_id: str) -> CancelTaskResponse:
    task = task_store.get(task_id)
    if not task:
        raise HTTPException(404, "任务不存在")
    ok = task_store.request_cancel(task_id)
    if not ok:
        raise HTTPException(
            409,
            f"任务当前状态为 {task.status}，无法中断",
        )
    updated = task_store.get(task_id)
    assert updated is not None
    return CancelTaskResponse(
        taskId=task_id,
        status=updated.status,
        cancelled=True,
    )
