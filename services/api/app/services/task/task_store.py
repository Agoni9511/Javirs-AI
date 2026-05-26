from __future__ import annotations

import time
import uuid
from typing import Callable

from app.services.task.models import TaskRecord, TaskStep, TaskStepStatus

StepListener = Callable[[TaskRecord], None]


class TaskStore:
    def __init__(self) -> None:
        self._tasks: dict[str, TaskRecord] = {}
        self._listeners: dict[str, list[StepListener]] = {}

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
