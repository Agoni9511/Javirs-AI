import unittest

from app.config.prompt_defaults import DEFAULT_PROMPTS


class PromptDefaultsCameraToolsTests(unittest.TestCase):
    def test_camera_builtin_tools_are_described_in_mcp_prompt(self) -> None:
        prompt = DEFAULT_PROMPTS["mcpTools"]

        self.assertIn("builtin__CaptureCameraFrame", prompt)
        self.assertIn("builtin__DescribeCameraScene", prompt)
        self.assertIn("看摄像头", prompt)


if __name__ == "__main__":
    unittest.main()
