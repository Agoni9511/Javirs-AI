"""请求级性能追踪（内存 span，供设置页 waterfall 展示）。"""

from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from time import perf_counter
from typing import Any

from app.observability.store import latest_trace_store


@dataclass
class TraceSpan:
    id: str
    parent_id: str | None
    name: str
    label: str
    start_ms: float
    duration_ms: float = 0.0
    status: str = "ok"
    attrs: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "parentId": self.parent_id,
            "name": self.name,
            "label": self.label,
            "startMs": round(self.start_ms, 1),
            "durationMs": round(self.duration_ms, 1),
            "status": self.status,
            "attrs": self.attrs,
        }


@dataclass
class RequestTrace:
    trace_id: str
    kind: str
    summary: str
    total_ms: float
    started_at: int
    status: str
    spans: list[TraceSpan]

    def to_dict(self) -> dict[str, Any]:
        return {
            "traceId": self.trace_id,
            "kind": self.kind,
            "summary": self.summary,
            "totalMs": round(self.total_ms, 1),
            "startedAt": self.started_at,
            "status": self.status,
            "spans": [span.to_dict() for span in self.spans],
        }


class TraceSession:
    def __init__(self, kind: str, summary: str) -> None:
        self.trace_id = f"tr_{uuid.uuid4().hex[:12]}"
        self.kind = kind
        self.summary = summary[:200]
        self.started_at = int(time.time() * 1000)
        self._start_perf = perf_counter()
        self.spans: list[TraceSpan] = []
        self.status = "ok"
        self._stack: list[str] = []

    def _elapsed_ms(self) -> float:
        return (perf_counter() - self._start_perf) * 1000

    def begin_span(self, name: str, label: str = "", **attrs: Any) -> str:
        span_id = f"sp_{uuid.uuid4().hex[:10]}"
        parent_id = self._stack[-1] if self._stack else None
        clean_attrs = {
            k: v for k, v in attrs.items() if v is not None and v != ""
        }
        self.spans.append(
            TraceSpan(
                id=span_id,
                parent_id=parent_id,
                name=name,
                label=label or name,
                start_ms=self._elapsed_ms(),
                attrs=clean_attrs,
            )
        )
        self._stack.append(span_id)
        return span_id

    def end_span(self, span_id: str, status: str = "ok") -> None:
        if self._stack and self._stack[-1] == span_id:
            self._stack.pop()
        for span in reversed(self.spans):
            if span.id == span_id and span.duration_ms <= 0:
                span.duration_ms = max(0.1, self._elapsed_ms() - span.start_ms)
                span.status = status
                break

    def finish(self, status: str = "ok") -> RequestTrace:
        self.status = status
        while self._stack:
            self.end_span(self._stack[-1], "error")
        return RequestTrace(
            trace_id=self.trace_id,
            kind=self.kind,
            summary=self.summary,
            total_ms=max(0.1, self._elapsed_ms()),
            started_at=self.started_at,
            status=self.status,
            spans=list(self.spans),
        )


_current_session: ContextVar[TraceSession | None] = ContextVar(
    "jarvis_trace_session",
    default=None,
)


def is_trace_enabled() -> bool:
    from app.config.settings import get_debug_config

    return get_debug_config().trace_enabled


@asynccontextmanager
async def request_trace(kind: str, summary: str):
    if not is_trace_enabled():
        yield None
        return

    session = TraceSession(kind, summary)
    token = _current_session.set(session)
    try:
        yield session
        trace = session.finish("ok")
        latest_trace_store.set(trace)
    except Exception:
        trace = session.finish("error")
        latest_trace_store.set(trace)
        raise
    finally:
        _current_session.reset(token)


@asynccontextmanager
async def span(name: str, label: str = "", **attrs: Any):
    session = _current_session.get()
    if session is None:
        yield
        return

    span_id = session.begin_span(name, label, **attrs)
    try:
        yield
    except Exception:
        session.end_span(span_id, "error")
        raise
    else:
        session.end_span(span_id, "ok")
