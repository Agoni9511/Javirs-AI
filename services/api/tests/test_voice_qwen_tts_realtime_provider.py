import asyncio
import json
import unittest
from unittest import mock

from app.config.settings import VoiceConfig
from app.services.voice.client import call_generate_voice
from app.services.voice.qwen_tts_realtime import (
    build_realtime_ws_url,
    build_session_update_body,
    build_ws_headers,
    is_qwen_tts_realtime_provider,
)
from app.services.voice.service import check_voice_reachable
from app.services.voice.stream import is_stream_mode


class VoiceQwenTTSRealtimeProviderTests(unittest.TestCase):
    def test_realtime_provider_reports_stream_mode(self) -> None:
        cfg = VoiceConfig(provider="qwen-tts-realtime", mode="stream")
        self.assertTrue(is_stream_mode(cfg))
        self.assertTrue(is_qwen_tts_realtime_provider(cfg))

    def test_voice_config_accepts_nested_qwen_tts_realtime_section(self) -> None:
        cfg = VoiceConfig.model_validate(
            {
                "provider": "qwen-tts-realtime",
                "qwenTts": {
                    "apiKey": "shared-key",
                    "voice": "Cherry",
                },
                "qwenTtsRealtime": {
                    "wsUrl": "wss://dashscope.aliyuncs.com/api-ws/v1/realtime",
                    "model": "qwen3-tts-flash-realtime",
                    "mode": "server_commit",
                    "responseFormat": "pcm",
                    "sampleRate": 24000,
                    "speechRate": 1.1,
                    "volume": 60,
                    "pitchRate": 0.95,
                    "workspaceId": "ws-123",
                },
            }
        )

        self.assertEqual(cfg.qwen_tts_realtime.model, "qwen3-tts-flash-realtime")
        self.assertEqual(cfg.qwen_tts_realtime.api_key, "shared-key")
        self.assertEqual(cfg.qwen_tts_realtime.voice, "Cherry")
        self.assertEqual(cfg.qwen_tts_realtime.workspace_id, "ws-123")

    def test_build_realtime_ws_url_appends_model_query(self) -> None:
        cfg = VoiceConfig.model_validate(
            {
                "provider": "qwen-tts-realtime",
                "qwenTtsRealtime": {
                    "wsUrl": "wss://dashscope.aliyuncs.com/api-ws/v1/realtime",
                    "model": "qwen3-tts-flash-realtime",
                },
            }
        )
        url = build_realtime_ws_url(cfg)
        self.assertIn("model=qwen3-tts-flash-realtime", url)

    def test_build_session_update_body_contains_realtime_fields(self) -> None:
        cfg = VoiceConfig.model_validate(
            {
                "provider": "qwen-tts-realtime",
                "qwenTts": {
                    "apiKey": "key-123",
                    "voice": "Cherry",
                },
                "qwenTtsRealtime": {
                    "mode": "server_commit",
                    "languageType": "Chinese",
                    "responseFormat": "pcm",
                    "sampleRate": 24000,
                    "speechRate": 1.05,
                    "volume": 55,
                    "pitchRate": 0.9,
                },
            }
        )

        payload = build_session_update_body(cfg)
        session = payload["session"]
        self.assertEqual(payload["type"], "session.update")
        self.assertEqual(session["voice"], "Cherry")
        self.assertEqual(session["mode"], "server_commit")
        self.assertEqual(session["response_format"], "pcm")
        self.assertEqual(session["speech_rate"], 1.05)
        self.assertEqual(session["volume"], 55)

    def test_build_ws_headers_contains_authorization_and_workspace(self) -> None:
        cfg = VoiceConfig.model_validate(
            {
                "provider": "qwen-tts-realtime",
                "qwenTts": {"apiKey": "key-123"},
                "qwenTtsRealtime": {"workspaceId": "ws-abc"},
            }
        )
        headers = build_ws_headers(cfg)
        self.assertEqual(headers["Authorization"], "Bearer key-123")
        self.assertEqual(headers["X-DashScope-WorkSpace"], "ws-abc")

    def test_call_generate_voice_uses_qwen_tts_realtime_provider(self) -> None:
        cfg = VoiceConfig(provider="qwen-tts-realtime")
        with mock.patch(
            "app.services.voice.client.call_qwen_tts_realtime_speech",
            new=mock.AsyncMock(return_value=[b"wav-bytes"]),
        ) as realtime_mock:
            result = asyncio.run(call_generate_voice(["测试一句"], cfg))

        realtime_mock.assert_awaited_once_with(["测试一句"], cfg)
        self.assertEqual(result, [b"wav-bytes"])

    def test_realtime_provider_reachability_uses_ws_probe(self) -> None:
        cfg = VoiceConfig(provider="qwen-tts-realtime")
        with mock.patch(
            "app.services.voice.service.check_qwen_tts_realtime_reachable",
            new=mock.AsyncMock(return_value=True),
        ) as probe_mock:
            reachable = asyncio.run(check_voice_reachable(cfg))

        probe_mock.assert_awaited_once_with(cfg)
        self.assertTrue(reachable)

    def test_iter_qwen_tts_realtime_events_yields_pcm_chunks(self) -> None:
        from app.services.voice.qwen_tts_realtime import iter_qwen_tts_realtime_events

        cfg = VoiceConfig.model_validate(
            {
                "provider": "qwen-tts-realtime",
                "qwenTts": {"apiKey": "key-123", "voice": "Cherry"},
            }
        )

        class FakeWs:
            recv_calls = 0

            async def send(self, _payload: str) -> None:
                return None

            async def recv(self) -> str:
                self.__class__.recv_calls += 1
                if self.__class__.recv_calls == 1:
                    return json.dumps({"type": "session.created", "session": {"id": "sess_1"}})
                if self.__class__.recv_calls == 2:
                    return json.dumps(
                        {
                            "type": "response.audio.delta",
                            "delta": "AQID",
                        }
                    )
                return json.dumps({"type": "session.finished"})

            async def __aenter__(self) -> "FakeWs":
                return self

            async def __aexit__(self, exc_type, exc, tb) -> None:
                return None

        FakeWs.recv_calls = 0

        async def collect() -> list[dict]:
            events: list[dict] = []
            with mock.patch(
                "app.services.voice.qwen_tts_realtime.websockets.connect",
                return_value=FakeWs(),
            ):
                async for item in iter_qwen_tts_realtime_events("你好", cfg):
                    events.append(item)
            return events

        events = asyncio.run(collect())
        self.assertEqual(events[0]["event"], "start")
        self.assertEqual(events[0]["format"], "pcm")
        self.assertEqual(events[1]["event"], "audio")
        self.assertEqual(events[1]["data"], b"\x01\x02\x03")
        self.assertEqual(events[2]["event"], "end")


if __name__ == "__main__":
    unittest.main()
