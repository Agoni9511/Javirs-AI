import asyncio
import base64
import unittest
from unittest import mock

from app.config.settings import VoiceConfig
from app.services.voice.client import (
    build_xfyun_super_tts_request,
    call_generate_voice,
)
from app.services.voice.service import check_voice_reachable
from app.services.voice.stream import is_stream_mode


class VoiceXfyunSuperProviderTests(unittest.TestCase):
    def test_xfyun_super_provider_reports_stream_mode(self) -> None:
        cfg = VoiceConfig(provider="xfyun-super", mode="stream")
        self.assertTrue(is_stream_mode(cfg))

    def test_build_xfyun_super_tts_request_uses_header_parameter_payload_shape(self) -> None:
        cfg = VoiceConfig.model_validate(
            {
                "provider": "xfyun-super",
                "common": {
                    "baseUrl": "wss://cbm01.cn-huabei-1.xf-yun.com/v1/private/mcd9m97e6",
                    "streamFormat": "mp3",
                },
                "xfyunSuper": {
                    "appId": "appid-123",
                    "vcn": "x5_lingfeiyi_flow",
                    "oralLevel": "mid",
                    "sparkAssist": 1,
                    "stopSplit": 0,
                    "remain": 0,
                    "speed": 60,
                    "volume": 70,
                    "pitch": 40,
                    "bgs": 1,
                    "reg": 2,
                    "rdn": 3,
                    "rhy": 1,
                    "audio": {
                        "encoding": "lame",
                        "sampleRate": 24000,
                        "channels": 1,
                        "bitDepth": 16,
                        "frameSize": 0,
                    },
                },
            }
        )

        payload = build_xfyun_super_tts_request("你好，超拟人。", cfg)

        self.assertEqual(payload["header"]["app_id"], "appid-123")
        self.assertEqual(payload["header"]["status"], 2)
        self.assertEqual(payload["parameter"]["oral"]["oral_level"], "mid")
        self.assertEqual(payload["parameter"]["oral"]["spark_assist"], 1)
        self.assertEqual(payload["parameter"]["tts"]["vcn"], "x5_lingfeiyi_flow")
        self.assertEqual(payload["parameter"]["tts"]["speed"], 60)
        self.assertEqual(payload["parameter"]["tts"]["volume"], 70)
        self.assertEqual(payload["parameter"]["tts"]["pitch"], 40)
        self.assertEqual(payload["parameter"]["tts"]["bgs"], 1)
        self.assertEqual(payload["parameter"]["tts"]["reg"], 2)
        self.assertEqual(payload["parameter"]["tts"]["rdn"], 3)
        self.assertEqual(payload["parameter"]["tts"]["rhy"], 1)
        self.assertEqual(payload["parameter"]["tts"]["audio"]["encoding"], "lame")
        self.assertEqual(payload["payload"]["text"]["format"], "plain")
        self.assertEqual(
            base64.b64decode(payload["payload"]["text"]["text"]).decode("utf-8"),
            "你好，超拟人。",
        )

    def test_call_generate_voice_uses_xfyun_super_provider(self) -> None:
        cfg = VoiceConfig(provider="xfyun-super")
        with mock.patch(
            "app.services.voice.client._call_xfyun_super_speech",
            new=mock.AsyncMock(return_value=[b"xfyun-super-mp3"]),
        ) as provider_mock:
            result = asyncio.run(call_generate_voice(["测试一句"], cfg))

        provider_mock.assert_awaited_once_with(["测试一句"], cfg)
        self.assertEqual(result, [b"xfyun-super-mp3"])

    def test_xfyun_super_reachability_uses_dedicated_probe(self) -> None:
        cfg = VoiceConfig(provider="xfyun-super")
        with mock.patch(
            "app.services.voice.service.check_xfyun_super_websocket_reachable",
            new=mock.AsyncMock(return_value=True),
        ) as probe_mock:
            reachable = asyncio.run(check_voice_reachable(cfg))

        probe_mock.assert_awaited_once_with(cfg)
        self.assertTrue(reachable)


if __name__ == "__main__":
    unittest.main()
