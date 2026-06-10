import asyncio
import unittest

from app.observability.store import latest_trace_store
from app.observability.trace import TraceSession, request_trace, span


class ObservabilityTraceTests(unittest.TestCase):
    def setUp(self) -> None:
        latest_trace_store._latest = None

    def test_trace_session_records_nested_spans(self) -> None:
        session = TraceSession("chat", "hello")
        root = session.begin_span("context.build", "构建上下文")
        child = session.begin_span("llm.round.1", "LLM 第 1 轮", model="test-model")
        session.end_span(child)
        session.end_span(root)
        trace = session.finish("ok")

        self.assertEqual(trace.kind, "chat")
        self.assertEqual(len(trace.spans), 2)
        self.assertEqual(trace.spans[1].parent_id, root)
        self.assertGreater(trace.spans[1].duration_ms, 0)
        payload = trace.to_dict()
        self.assertIn("traceId", payload)
        self.assertEqual(payload["spans"][0]["name"], "context.build")

    def test_request_trace_stores_latest(self) -> None:
        async def run() -> None:
            async with request_trace("task", "do something"):
                async with span("task.prepare", "任务准备"):
                    pass

        asyncio.run(run())
        stored = latest_trace_store.get()
        self.assertIsNotNone(stored)
        assert stored is not None
        self.assertEqual(stored.kind, "task")
        self.assertTrue(any(s.name == "task.prepare" for s in stored.spans))


if __name__ == "__main__":
    unittest.main()
