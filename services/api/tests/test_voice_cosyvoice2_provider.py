import asyncio
import base64
import unittest
from unittest import mock

from app.config.settings import VoiceConfig
from app.services.voice.client import call_generate_voice
from app.services.voice.cosyvoice2 import build_cosyvoice2_speech_body
from app.services.voice.service import check_voice_reachable
from app.services.voice.stream import is_stream_mode


class VoiceCosyVoice2ProviderTests(unittest.TestCase):
    def test_cosyvoice2_provider_reports_stream_mode(self) -> None:
        cfg = VoiceConfig(provider="cosyvoice2", mode="stream")
        self.assertTrue(is_stream_mode(cfg))

    def test_voice_config_accepts_nested_cosyvoice2_section(self) -> None:
        cfg = VoiceConfig.model_validate(
            {
                "provider": "cosyvoice2",
                "mode": "stream",
                "cosyvoice2": {
                    "baseUrl": "https://example.com",
                    "token": "token-123",
                    "model": "CosyVoice2-0.5B",
                    "mode": "natural_language_replication",
                    "referenceAudioId": "ref-123",
                    "outputFormat": "mp3",
                    "sampleRate": 24000,
                    "bitRate": 128000,
                    "volume": 1.25,
                    "speed": 0.95,
                    "instruct": "用温柔一点的语气。",
                },
            }
        )

        self.assertEqual(cfg.cosyvoice2_base_url, "https://example.com")
        self.assertEqual(cfg.cosyvoice2_token, "token-123")
        self.assertEqual(cfg.cosyvoice2_reference_audio_id, "ref-123")
        self.assertEqual(cfg.cosyvoice2_speed, 0.95)

    def test_build_cosyvoice2_request_contains_model_input_parameters(self) -> None:
        cfg = VoiceConfig.model_validate(
            {
                "provider": "cosyvoice2",
                "cosyvoice2": {
                    "baseUrl": "https://example.com",
                    "token": "token-123",
                    "model": "CosyVoice2-0.5B",
                    "mode": "natural_language_replication",
                    "referenceAudioId": "ref-123",
                    "outputFormat": "mp3",
                    "sampleRate": 24000,
                    "bitRate": 128000,
                    "volume": 1.0,
                    "speed": 1.1,
                    "instruct": "偏播音腔。",
                },
            }
        )

        payload = build_cosyvoice2_speech_body("你好，CosyVoice2。", cfg, stream=True)

        self.assertEqual(payload["model"], "CosyVoice2-0.5B")
        self.assertEqual(payload["input"]["mode"], "natural_language_replication")
        self.assertEqual(payload["input"]["reference_audio_id"], "ref-123")
        self.assertEqual(payload["parameters"]["output_format"], "mp3")
        self.assertEqual(payload["parameters"]["sample_rate"], 24000)
        self.assertEqual(payload["parameters"]["bit_rate"], 128000)
        self.assertEqual(payload["parameters"]["speed"], 1.1)
        self.assertEqual(payload["input"]["instruct"], "偏播音腔。")
        self.assertTrue(payload["stream"])

    def test_call_generate_voice_uses_cosyvoice2_provider(self) -> None:
        cfg = VoiceConfig(provider="cosyvoice2")
        with mock.patch(
            "app.services.voice.client.call_cosyvoice2_speech",
            new=mock.AsyncMock(return_value=[b"cosyvoice2-mp3"]),
        ) as cosy_mock:
            result = asyncio.run(call_generate_voice(["测试一句"], cfg))

        cosy_mock.assert_awaited_once_with(["测试一句"], cfg)
        self.assertEqual(result, [b"cosyvoice2-mp3"])

    def test_cosyvoice2_provider_reachability_uses_http_probe(self) -> None:
        cfg = VoiceConfig(provider="cosyvoice2")
        with mock.patch(
            "app.services.voice.service.check_cosyvoice2_http_reachable",
            new=mock.AsyncMock(return_value=True),
        ) as probe_mock:
            reachable = asyncio.run(check_voice_reachable(cfg))

        probe_mock.assert_awaited_once_with(cfg)
        self.assertTrue(reachable)


if __name__ == "__main__":
    unittest.main()
