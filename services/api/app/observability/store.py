"""内存中仅保留最新一条请求 trace。"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.observability.trace import RequestTrace


class LatestTraceStore:
    def __init__(self) -> None:
        self._latest: RequestTrace | None = None

    def set(self, trace: RequestTrace) -> None:
        self._latest = trace

    def get(self) -> RequestTrace | None:
        return self._latest


latest_trace_store = LatestTraceStore()
