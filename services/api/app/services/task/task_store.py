from __future__ import annotations

import asyncio
import time
import uuid
from typing import Callable

from app.services.task.models import TaskRecord, TaskStep, TaskStepStatus

StepListener = Callable[[TaskRecord], None]


class TaskCancelledError(Exception):
    """任务被用户中断。"""


class TaskStore:
    def __init__(self) -> None:
        self._tasks: dict[str, TaskRecord] = {}
        self._listeners: dict[str, list[StepListener]] = {}
        self._cancelled: set[str] = set()
        self._running_jobs: dict[str, asyncio.Task[None]] = {}

    def create(self, prompt: str) -> TaskRecord:
        now = int(time.time() * 1000)
        task = TaskRecord(
            id=str(uuid.uuid4()),
            prompt=prompt.strip(),
            status="pending",
            createdAt=now,
            updatedAt=now,
            steps=[
                TaskStep(
                    id=str(uuid.uuid4()),
                    label="已接收任务",
                    detail=prompt.strip()[:200],
                    status="done",
                    createdAt=now,
                )
            ],
        )
        self._tasks[task.id] = task
        return task

    def get(self, task_id: str) -> TaskRecord | None:
        return self._tasks.get(task_id)

    def is_cancelled(self, task_id: str) -> bool:
        return task_id in self._cancelled

    def register_running_job(self, task_id: str, job: asyncio.Task[None]) -> None:
        self._running_jobs[task_id] = job

    def clear_running_job(self, task_id: str) -> None:
        self._running_jobs.pop(task_id, None)

    def request_cancel(self, task_id: str) -> bool:
        """请求中断；立即更新任务状态，并尝试取消后台 asyncio 任务。"""
        task = self._tasks.get(task_id)
        if not task or task.status not in ("pending", "running"):
            return False
        self._cancelled.add(task_id)
        job = self._running_jobs.get(task_id)
        if job and not job.done():
            job.cancel()
        self.mark_cancelled(task_id)
        return True

    def mark_cancelled(self, task_id: str) -> None:
        task = self._tasks.get(task_id)
        if not task or task.status == "cancelled":
            return
        now = int(time.time() * 1000)
        for step in task.steps:
            if step.status == "running":
                step.status = "error"
                step.detail = "已中断"
        task.steps.append(
            TaskStep(
                id=str(uuid.uuid4()),
                label="任务已中断",
                detail="用户中止执行",
                status="error",
                createdAt=now,
            )
        )
        task.status = "cancelled"
        task.reply = "（任务已由用户中断，后续工具步骤已停止。）"
        task.error = None
        self._touch(task)

    def abort_if_cancelled(self, task_id: str) -> None:
        if self.is_cancelled(task_id):
            raise TaskCancelledError(task_id)

    def _touch(self, task: TaskRecord) -> None:
        task.updated_at = int(time.time() * 1000)
        for fn in self._listeners.get(task.id, []):
            try:
                fn(task)
            except Exception:
                pass

    def set_status(self, task_id: str, status: str, error: str | None = None) -> None:
        task = self._tasks.get(task_id)
        if not task:
            return
        if task.status in ("cancelled", "completed", "failed"):
            return
        task.status = status  # type: ignore[assignment]
        if error:
            task.error = error
        self._touch(task)

    def append_step(
        self,
        task_id: str,
        label: str,
        detail: str = "",
        *,
        status: TaskStepStatus = "running",
        tool: str | None = None,
    ) -> TaskStep:
        task = self._tasks[task_id]
        if task.status == "cancelled":
            return TaskStep(
                id=str(uuid.uuid4()),
                label=label,
                detail=detail,
                status=status,
                tool=tool,
                createdAt=int(time.time() * 1000),
            )
        step = TaskStep(
            id=str(uuid.uuid4()),
            label=label,
            detail=detail[:500],
            status=status,
            tool=tool,
            createdAt=int(time.time() * 1000),
        )
        task.steps.append(step)
        self._touch(task)
        return step

    def update_step(
        self,
        task_id: str,
        step_id: str,
        *,
        status: TaskStepStatus,
        detail: str | None = None,
    ) -> None:
        task = self._tasks.get(task_id)
        if not task:
            return
        for step in task.steps:
            if step.id == step_id:
                step.status = status
                if detail is not None:
                    step.detail = detail[:500]
                break
        self._touch(task)

    def complete(
        self,
        task_id: str,
        reply: str,
        images: list[str],
        thinking: list[str],
    ) -> None:
        task = self._tasks[task_id]
        if task.status == "cancelled":
            return
        now = int(time.time() * 1000)
        task.steps.append(
            TaskStep(
                id=str(uuid.uuid4()),
                label="任务完成",
                detail=reply[:200] if reply else "（无摘要）",
                status="done",
                createdAt=now,
            )
        )
        task.reply = reply
        task.images = images
        task.thinking = thinking
        task.status = "completed"
        self._touch(task)


task_store = TaskStore()
