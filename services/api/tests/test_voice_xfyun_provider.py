import asyncio
import base64
import json
import unittest
from unittest import mock
from urllib.parse import parse_qs, urlparse

from app.config.settings import VoiceConfig
from app.services.voice.client import (
    build_xfyun_auth_url,
    build_xfyun_tts_request,
    call_generate_voice,
)
from app.services.voice.service import check_voice_reachable
from app.services.voice.stream import is_stream_mode


class VoiceXfyunProviderTests(unittest.TestCase):
    def test_xfyun_provider_can_report_stream_mode(self) -> None:
        cfg = VoiceConfig(provider="xfyun", mode="stream")
        self.assertTrue(is_stream_mode(cfg))

    def test_build_xfyun_auth_url_contains_expected_query_fields(self) -> None:
        cfg = VoiceConfig(
            provider="xfyun",
            base_url="wss://tts-api.xfyun.cn/v2/tts",
            xfyun_app_id="appid-123",
            xfyun_api_key="key-123",
            xfyun_api_secret="secret-123",
        )

        url = build_xfyun_auth_url(cfg, date_rfc1123="Thu, 01 Aug 2019 01:53:21 GMT")
        parsed = urlparse(url)
        query = parse_qs(parsed.query)

        self.assertEqual(parsed.scheme, "wss")
        self.assertEqual(parsed.netloc, "tts-api.xfyun.cn")
        self.assertEqual(query["host"], ["tts-api.xfyun.cn"])
        self.assertEqual(query["date"], ["Thu, 01 Aug 2019 01:53:21 GMT"])
        authorization = base64.b64decode(query["authorization"][0]).decode("utf-8")
        self.assertIn('api_key="key-123"', authorization)
        self.assertIn('algorithm="hmac-sha256"', authorization)
        self.assertIn('headers="host date request-line"', authorization)
        self.assertIn('signature="', authorization)

    def test_build_xfyun_tts_request_encodes_text_and_business_fields(self) -> None:
        cfg = VoiceConfig(
            provider="xfyun",
            xfyun_app_id="appid-123",
            xfyun_vcn="x4_guanshan",
            xfyun_aue="lame",
            xfyun_auf="audio/L16;rate=16000",
            xfyun_speed=60,
            xfyun_volume=70,
            xfyun_pitch=40,
            xfyun_tte="UTF8",
            xfyun_reg="2",
            xfyun_rdn="1",
        )

        payload = build_xfyun_tts_request("你好，Jarvis。", cfg)

        self.assertEqual(payload["common"]["app_id"], "appid-123")
        self.assertEqual(payload["business"]["vcn"], "x4_guanshan")
        self.assertEqual(payload["business"]["aue"], "lame")
        self.assertEqual(payload["business"]["sfl"], 1)
        self.assertEqual(payload["business"]["speed"], 60)
        self.assertEqual(payload["business"]["volume"], 70)
        self.assertEqual(payload["business"]["pitch"], 40)
        self.assertEqual(payload["business"]["tte"], "UTF8")
        self.assertEqual(payload["business"]["reg"], "2")
        self.assertEqual(payload["business"]["rdn"], "1")
        self.assertEqual(payload["data"]["status"], 2)
        self.assertEqual(
            base64.b64decode(payload["data"]["text"]).decode("utf-8"),
            "你好，Jarvis。",
        )

    def test_call_generate_voice_uses_xfyun_provider(self) -> None:
        cfg = VoiceConfig(provider="xfyun")
        with mock.patch(
            "app.services.voice.client._call_xfyun_speech",
            new=mock.AsyncMock(return_value=[b"xfyun-mp3"]),
        ) as xfyun_mock:
            result = asyncio.run(call_generate_voice(["测试一句"], cfg))

        xfyun_mock.assert_awaited_once_with(["测试一句"], cfg)
        self.assertEqual(result, [b"xfyun-mp3"])

    def test_xfyun_provider_reachability_uses_websocket_probe(self) -> None:
        cfg = VoiceConfig(provider="xfyun")
        with mock.patch(
            "app.services.voice.service.check_xfyun_websocket_reachable",
            new=mock.AsyncMock(return_value=True),
        ) as probe_mock:
            reachable = asyncio.run(check_voice_reachable(cfg))

        probe_mock.assert_awaited_once_with(cfg)
        self.assertTrue(reachable)


if __name__ == "__main__":
    unittest.main()
