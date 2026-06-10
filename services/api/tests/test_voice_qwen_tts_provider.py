import asyncio
import unittest
from unittest import mock

from app.config.settings import VoiceConfig
from app.services.voice.client import call_generate_voice
from app.services.voice.qwen_tts import build_qwen_tts_speech_body, repair_streaming_wav_chunk
from app.services.voice.service import check_voice_reachable
from app.services.voice.stream import is_stream_mode


class VoiceQwenTTSProviderTests(unittest.TestCase):
    def test_qwen_tts_provider_reports_stream_mode(self) -> None:
        cfg = VoiceConfig(provider="qwen-tts", mode="stream")
        self.assertTrue(is_stream_mode(cfg))

    def test_voice_config_accepts_nested_qwen_tts_section(self) -> None:
        cfg = VoiceConfig.model_validate(
            {
                "provider": "qwen-tts",
                "qwenTts": {
                    "baseUrl": "https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation",
                    "apiKey": "key-123",
                    "model": "qwen3-tts-flash",
                    "voice": "Cherry",
                    "format": "wav",
                    "sampleRate": 24000,
                    "volume": 1.0,
                    "speed": 1.1,
                    "pitch": 0.95,
                },
            }
        )

        self.assertEqual(cfg.qwen_tts_api_key, "key-123")
        self.assertEqual(cfg.qwen_tts_model, "qwen3-tts-flash")
        self.assertEqual(cfg.qwen_tts_voice, "Cherry")
        self.assertEqual(cfg.qwen_tts_speed, 1.1)

    def test_build_qwen_tts_request_contains_voice_model_and_parameters(self) -> None:
        cfg = VoiceConfig.model_validate(
            {
                "provider": "qwen-tts",
                "qwenTts": {
                    "baseUrl": "https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation",
                    "apiKey": "key-123",
                    "model": "qwen3-tts-flash",
                    "voice": "Cherry",
                    "format": "wav",
                    "sampleRate": 24000,
                    "volume": 1.0,
                    "speed": 1.05,
                    "pitch": 0.9,
                },
            }
        )

        payload = build_qwen_tts_speech_body("你好，Qwen-TTS。", cfg)

        self.assertEqual(payload["model"], "qwen3-tts-flash")
        self.assertEqual(payload["input"]["voice"], "Cherry")
        self.assertEqual(payload["parameters"]["format"], "wav")
        self.assertEqual(payload["parameters"]["sample_rate"], 24000)
        self.assertEqual(payload["parameters"]["speed"], 1.05)
        self.assertEqual(payload["parameters"]["pitch"], 0.9)

    def test_repair_streaming_wav_chunk_fixes_invalid_riff_size(self) -> None:
        pcm = b"\x01\x00" * 100
        broken = (
            b"RIFF"
            + (0x7FFFFFFF).to_bytes(4, "little")
            + b"WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00"
            + (24000).to_bytes(4, "little")
            + (48000).to_bytes(4, "little")
            + b"\x02\x00\x10\x00"
            + b"data"
            + (0x7FFFFFF0).to_bytes(4, "little")
            + pcm
        )
        fixed = repair_streaming_wav_chunk(broken)
        self.assertTrue(len(fixed) < 1000)
        self.assertEqual(fixed[:4], b"RIFF")
        self.assertEqual(int.from_bytes(fixed[4:8], "little") + 8, len(fixed))

    def test_call_generate_voice_uses_qwen_tts_provider(self) -> None:
        cfg = VoiceConfig(provider="qwen-tts")
        with mock.patch(
            "app.services.voice.client.call_qwen_tts_speech",
            new=mock.AsyncMock(return_value=[b"qwen-tts-audio"]),
        ) as qwen_mock:
            result = asyncio.run(call_generate_voice(["测试一句"], cfg))

        qwen_mock.assert_awaited_once_with(["测试一句"], cfg)
        self.assertEqual(result, [b"qwen-tts-audio"])

    def test_qwen_tts_provider_reachability_uses_http_probe(self) -> None:
        cfg = VoiceConfig(provider="qwen-tts")
        with mock.patch(
            "app.services.voice.service.check_qwen_tts_http_reachable",
            new=mock.AsyncMock(return_value=True),
        ) as probe_mock:
            reachable = asyncio.run(check_voice_reachable(cfg))

        probe_mock.assert_awaited_once_with(cfg)
        self.assertTrue(reachable)


if __name__ == "__main__":
    unittest.main()
