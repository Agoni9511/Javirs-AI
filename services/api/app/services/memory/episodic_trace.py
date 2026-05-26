from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Literal

TraceStatus = Literal["done", "error", "running"]


@dataclass
class TraceStep:
    label: str
    detail: str = ""
    status: TraceStatus = "done"
    tool: str | None = None
    step_id: str = field(default_factory=lambda: str(uuid.uuid4()))


@dataclass
class ToolTraceCollector:
    steps: list[TraceStep] = field(default_factory=list)
    _pending_id: str | None = None

    async def on_tool_start(self, tool_name: str, arguments: dict) -> None:
        args_preview = ", ".join(f"{k}={v!r}" for k, v in list(arguments.items())[:3])
        step = TraceStep(
            label=f"调用 {tool_name}",
            detail=args_preview or "…",
            status="running",
            tool=tool_name,
        )
        self.steps.append(step)
        self._pending_id = step.step_id

    async def on_tool_end(self, tool_name: str, ok: bool, preview: str) -> None:
        detail = preview[:500] or ("成功" if ok else "失败")
        status: TraceStatus = "done" if ok else "error"
        if self._pending_id:
            for step in self.steps:
                if step.step_id == self._pending_id:
                    step.status = status
                    step.detail = detail
                    break
            self._pending_id = None
        else:
            self.steps.append(
                TraceStep(
                    label=f"调用 {tool_name}",
                    detail=detail,
                    status=status,
                    tool=tool_name,
                )
            )

    def tool_step_count(self) -> int:
        return len([s for s in self.steps if s.tool or s.status == "error"])
